# Copyright 2025 Amazon Inc

# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""AgentCore-specific IAM role creation and management."""

import json
import time

from boto3 import Session

from nova_act.cli.core.clients.iam.client import IAMClient
from nova_act.cli.core.clients.iam.types import (
    CreateRoleRequest,
    PutRolePolicyRequest,
)
from nova_act.cli.core.exceptions import ExecutionError

# Inline policies that older CLI versions attached and that must be removed from existing roles.
# CodeBuildPolicy let workflow code start builds on the shared CodeBuild project, which runs
# under whichever workflow role deployed last. Only the deploying CLI user starts builds.
REVOKED_INLINE_POLICIES = ("CodeBuildPolicy",)


class AgentCoreRoleCreator:
    """Creates and manages IAM roles for AgentCore workflows."""

    def __init__(self, session: Session | None, account_id: str, region: str):
        self.account_id = account_id
        self.region = region
        self.iam_client = IAMClient(session=session, region=region)

    def create_default_execution_role(self, workflow_name: str) -> str:
        """Create or return existing default execution role for workflow."""
        role_name = f"nova-act-{workflow_name}-role"
        role_arn = f"arn:aws:iam::{self.account_id}:role/{role_name}"

        if self.iam_client.role_exists(role_name=role_name):
            print(f"Using existing IAM role: {role_arn}")
            self._reconcile_role_policies(role_name)
            return role_arn

        return self._create_role_with_policies(role_name=role_name, workflow_name=workflow_name)

    def _reconcile_role_policies(self, role_name: str) -> None:
        """Update trust policy and re-apply all inline policies on an existing role."""
        trust_policy = self._build_trust_policy()

        current_role = self.iam_client.get_role(role_name)
        current_trust = current_role.Role.get("AssumeRolePolicyDocument", {})
        trust_changed = json.dumps(current_trust, sort_keys=True) != json.dumps(trust_policy, sort_keys=True)

        if trust_changed:
            self.iam_client.update_assume_role_policy(
                role_name=role_name,
                policy_document=json.dumps(trust_policy),
            )
            print("Updated trust policy. Waiting for IAM propagation...")
            time.sleep(10)

        self._attach_inline_policies(role_name)
        self._remove_revoked_inline_policies(role_name)

    def _remove_revoked_inline_policies(self, role_name: str) -> None:
        """Delete inline policies that earlier CLI versions attached but are no longer granted."""
        for policy_name in REVOKED_INLINE_POLICIES:
            try:
                self.iam_client.delete_role_policy_if_exists(role_name=role_name, policy_name=policy_name)
            except ExecutionError as e:
                # Do not fail the deploy; tell the user how to remove the policy once.
                print(
                    f"WARNING: Role {role_name} still has inline policy {policy_name}, which this CLI version "
                    f"no longer grants (workflow code does not need CodeBuild access). Your deployment will "
                    f"continue, but the CLI could not remove the policy: {e}\n"
                    f"To fix this and stop this warning, do one of the following once:\n"
                    f"  - Add iam:DeleteRolePolicy to your CLI permissions, then redeploy.\n"
                    f"  - Run: aws iam delete-role-policy --role-name {role_name} --policy-name {policy_name}"
                )

    def _create_role_with_policies(self, role_name: str, workflow_name: str) -> str:
        """Create IAM role with required policies for AgentCore."""
        trust_policy = self._build_trust_policy()

        create_request = CreateRoleRequest(
            RoleName=role_name,
            AssumeRolePolicyDocument=json.dumps(trust_policy),
            Description=f"Execution role for Nova Act workflow: {workflow_name}",
        )

        response = self.iam_client.create_role(create_request)
        role_arn = str(response.Role["Arn"])
        print(f"Created IAM role: {role_arn}")

        self._attach_inline_policies(role_name)

        print(f"Attached all required permissions to role: {role_arn}")
        print("Waiting for IAM role to propagate...")
        time.sleep(10)

        return role_arn

    def _build_trust_policy(self) -> dict[str, object]:
        """Build trust policy for AgentCore and CodeBuild services."""
        return {
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Sid": "AssumeRolePolicy",
                    "Effect": "Allow",
                    "Principal": {"Service": "bedrock-agentcore.amazonaws.com"},
                    "Action": "sts:AssumeRole",
                    "Condition": {
                        "StringEquals": {"aws:SourceAccount": self.account_id},
                        "ArnLike": {"aws:SourceArn": f"arn:aws:bedrock-agentcore:{self.region}:{self.account_id}:*"},
                    },
                },
                {
                    "Sid": "CodeBuildAssumeRolePolicy",
                    "Effect": "Allow",
                    "Principal": {"Service": "codebuild.amazonaws.com"},
                    "Action": "sts:AssumeRole",
                    "Condition": {
                        "StringEquals": {"aws:SourceAccount": self.account_id},
                        "ArnLike": {
                            "aws:SourceArn": f"arn:aws:codebuild:{self.region}:{self.account_id}:project/nova-act-*"
                        },
                    },
                },
            ],
        }

    def _attach_inline_policies(self, role_name: str) -> None:
        """Attach inline policies to role."""
        policies = self._get_inline_policies()

        for policy_name, policy_document in policies.items():
            request = PutRolePolicyRequest(
                RoleName=role_name,
                PolicyName=policy_name,
                PolicyDocument=json.dumps(policy_document),
            )
            self.iam_client.put_role_policy(request)

    def _get_inline_policies(self) -> dict[str, dict[str, object]]:
        """Get all inline policy definitions."""
        return {
            "ECRAccessPolicy": {
                "Version": "2012-10-17",
                "Statement": [
                    {
                        "Effect": "Allow",
                        "Action": ["ecr:GetAuthorizationToken"],
                        "Resource": "*",
                    },
                    {
                        "Effect": "Allow",
                        "Action": [
                            "ecr:BatchGetImage",
                            "ecr:GetDownloadUrlForLayer",
                            "ecr:BatchCheckLayerAvailability",
                            "ecr:CompleteLayerUpload",
                            "ecr:InitiateLayerUpload",
                            "ecr:PutImage",
                            "ecr:UploadLayerPart",
                        ],
                        "Resource": f"arn:aws:ecr:{self.region}:{self.account_id}:repository/nova-act-*",
                    },
                ],
            },
            "CloudWatchLogsPolicy": {
                "Version": "2012-10-17",
                "Statement": [
                    {
                        "Effect": "Allow",
                        "Action": [
                            "logs:CreateLogGroup",
                            "logs:CreateLogStream",
                            "logs:PutLogEvents",
                            "logs:DescribeLogStreams",
                            "logs:DescribeLogGroups",
                        ],
                        "Resource": "*",
                    }
                ],
            },
            "XRayPolicy": {
                "Version": "2012-10-17",
                "Statement": [
                    {
                        "Effect": "Allow",
                        "Action": [
                            "xray:PutTraceSegments",
                            "xray:PutTelemetryRecords",
                            "xray:GetSamplingRules",
                            "xray:GetSamplingTargets",
                        ],
                        "Resource": "*",
                    }
                ],
            },
            "CloudWatchMetricsPolicy": {
                "Version": "2012-10-17",
                "Statement": [
                    {
                        "Effect": "Allow",
                        "Action": ["cloudwatch:PutMetricData"],
                        "Resource": "*",
                        "Condition": {"StringEquals": {"cloudwatch:namespace": "bedrock-agentcore"}},
                    }
                ],
            },
            "BedrockAgentCorePolicy": {
                "Version": "2012-10-17",
                "Statement": [
                    {
                        "Effect": "Allow",
                        "Action": [
                            "bedrock-agentcore:GetBrowserSession",
                            "bedrock-agentcore:StartBrowserSession",
                            "bedrock-agentcore:StopBrowserSession",
                            "bedrock-agentcore:UpdateBrowserStream",
                            "bedrock-agentcore:DeleteBrowser",
                            "bedrock-agentcore:GetBrowser",
                            "bedrock-agentcore:ConnectBrowserAutomationStream",
                            "bedrock-agentcore:ListBrowsers",
                            "bedrock-agentcore:ListBrowserSessions",
                            "bedrock-agentcore:CreateBrowser",
                            "bedrock-agentcore:ConnectBrowserLiveViewStream",
                        ],
                        "Resource": "*",
                    }
                ],
            },
            "S3AccessPolicy": {
                "Version": "2012-10-17",
                "Statement": [
                    {
                        "Effect": "Allow",
                        "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"],
                        "Resource": "arn:aws:s3:::nova-act-*/*",
                    },
                    {
                        "Effect": "Allow",
                        "Action": [
                            "s3:ListBucket",
                            "s3:CreateBucket",
                            "s3:GetBucketLocation",
                            "s3:HeadBucket",
                            "s3:PutBucketPublicAccessBlock",
                            "s3:GetBucketPublicAccessBlock",
                            "s3:PutBucketEncryption",
                            "s3:GetBucketEncryption",
                            "s3:PutBucketVersioning",
                            "s3:GetBucketVersioning",
                        ],
                        "Resource": "arn:aws:s3:::nova-act-*",
                    },
                    {"Effect": "Allow", "Action": ["s3:ListAllMyBuckets"], "Resource": "*"},
                ],
            },
            "NovaActPolicy": {
                "Version": "2012-10-17",
                "Statement": [
                    {
                        # The nova-act data-plane calls an agent runtime makes: create, read and update runs,
                        # read the workflow definition, create sessions and acts, and invoke act steps. Scoped to nova-act resources in
                        # this account and region.
                        "Effect": "Allow",
                        "Action": [
                            "nova-act:CreateWorkflowRun",
                            "nova-act:GetWorkflowRun",
                            "nova-act:UpdateWorkflowRun",
                            "nova-act:ListWorkflowRuns",
                            "nova-act:GetWorkflowDefinition",
                            "nova-act:CreateSession",
                            "nova-act:CreateAct",
                            "nova-act:UpdateAct",
                            "nova-act:InvokeActStep",
                        ],
                        "Resource": f"arn:aws:nova-act:{self.region}:{self.account_id}:*",
                    },
                ],
            },
        }
