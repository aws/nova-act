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
"""
Type definitions for workflow definition operations.
"""

from datetime import datetime

from pydantic import BaseModel


class ExportConfig(BaseModel):
    s3BucketName: str
    s3KeyPrefix: str | None = None


class CreateWorkflowDefinitionRequest(BaseModel):
    name: str
    description: str | None = None
    exportConfig: ExportConfig | None = None
    clientToken: str | None = None


class CreateWorkflowDefinitionResponse(BaseModel):
    pass


class GetWorkflowDefinitionRequest(BaseModel):
    workflowDefinitionName: str


class GetWorkflowDefinitionResponse(BaseModel):
    name: str
    arn: str
    createdAt: datetime
    description: str | None = None
    exportConfig: ExportConfig | None = None
    status: str


class DeleteWorkflowDefinitionRequest(BaseModel):
    workflowDefinitionName: str


class DeleteWorkflowDefinitionResponse(BaseModel):
    pass


class ListWorkflowDefinitionsRequest(BaseModel):
    maxResults: int | None = None
    nextToken: str | None = None
    sortOrder: str | None = None


class WorkflowDefinitionSummary(BaseModel):
    workflowDefinitionArn: str
    workflowDefinitionName: str
    createdAt: datetime
    status: str


class ListWorkflowDefinitionsResponse(BaseModel):
    workflowDefinitionSummaries: list[WorkflowDefinitionSummary]
    nextToken: str | None = None


class ListWorkflowRunsRequest(BaseModel):
    workflowDefinitionName: str
    maxResults: int | None = None
    nextToken: str | None = None
    sortOrder: str | None = None


class WorkflowRunSummary(BaseModel):
    workflowRunArn: str
    workflowRunId: str
    status: str
    startedAt: datetime | None = None  # None until the run starts
    endedAt: datetime | None = None
    traceLocation: str | None = None


class ListWorkflowRunsResponse(BaseModel):
    workflowRunSummaries: list[WorkflowRunSummary]
    nextToken: str | None = None
