FROM public.ecr.aws/docker/library/python:3.12-slim

# Set working directory
WORKDIR /app

# Install system dependencies. libatomic1 is required by the Playwright driver's bundled node
# (python:3.12-slim omits it); without it `playwright install` below exits 127 with
# "libatomic.so.1: cannot open shared object file" on both x86_64 and arm64.
RUN apt-get update && apt-get install -y \
    curl \
    libatomic1 \
    && rm -rf /var/lib/apt/lists/*

# Install dependencies before copying the app, so in local Docker builds this (slow) layer stays cached
# when only the source changes. Copy only the manifest first, install it, then bring in the source.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application files.
COPY . .

# Opt-in (`act workflow deploy --bundle-wheels`): install the project's wheels/*.whl last, in two steps.
# 1. `--force-reinstall --no-deps` swaps in the bundled build, even when the same version is installed.
# 2. A plain install then adds the wheels' dependencies that are still missing. pip's default
#    only-if-needed strategy leaves an installed package alone when it satisfies the wheel, so versions
#    pinned in requirements.txt (the cached layer above) stay. Without the flag, wheels/ is ignored.
RUN if [ "{{bundle_wheels}}" = "true" ] && ls wheels/*.whl >/dev/null 2>&1; then \
      { pip install --no-cache-dir --force-reinstall --no-deps wheels/*.whl && \
        pip install --no-cache-dir wheels/*.whl; } || { \
        echo "ERROR: installing wheels/ failed. Each wheel must install on this image (linux/arm64, Python" \
             "3.12): bundle a pure-Python wheel (py3-none-any) or one built for manylinux aarch64 and cp312." \
             "See the pip error above." >&2; exit 1; }; \
    fi

# Create non-root user for security
RUN useradd -m -u 1000 appuser && chown -R appuser:appuser /app

# Install Playwright browsers and copy to appuser's home
RUN python -m playwright install --with-deps chromium && \
    mkdir -p /home/appuser/.cache && \
    cp -r /root/.cache/ms-playwright /home/appuser/.cache/ && \
    chown -R appuser:appuser /home/appuser/.cache

USER appuser

# Expose AgentCore standard port
EXPOSE 8080

# Set environment variables
ENV PYTHONPATH=/app
ENV AWS_DEFAULT_REGION={{region}}
ENV ENTRY_POINT={{entry_point}}
ENV NOVA_ACT_SKIP_PLAYWRIGHT_INSTALL=1

# Start the application
CMD ["python", "-m", "agentcore_handler"]
