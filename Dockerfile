FROM node:22-trixie

# Install Python 3.11, pip, GitHub CLI, and other tools
RUN apt-get update && apt-get install -y \
    python3 \
    python3-pip \
    python3-venv \
    tmux \
    curl \
    gpg \
    && mkdir -p /etc/apt/keyrings \
    && curl -fsSL https://cli.github.com/packages/githubcli-archive-keyring.gpg | gpg --dearmor -o /etc/apt/keyrings/githubcli-archive-keyring.gpg \
    && chmod go+r /etc/apt/keyrings/githubcli-archive-keyring.gpg \
    && echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/githubcli-archive-keyring.gpg] https://cli.github.com/packages stable main" > /etc/apt/sources.list.d/github-cli.list \
    && apt-get update \
    && apt-get install -y gh \
    && rm -rf /var/lib/apt/lists/* \
    && curl -fsSL https://github.com/sxyazi/yazi/releases/latest/download/yazi-aarch64-unknown-linux-gnu.zip -o /tmp/yazi.zip \
    && unzip /tmp/yazi.zip -d /tmp/yazi \
    && mv /tmp/yazi/yazi-aarch64-unknown-linux-gnu/yazi /usr/local/bin/ \
    && rm -rf /tmp/yazi /tmp/yazi.zip

# Install Claude Code via native installer, then make it globally available
RUN curl -fsSL https://claude.ai/install.sh | bash && \
    cp /root/.local/bin/claude /usr/local/bin/claude

# Copy the plugin into the container
WORKDIR /app
COPY billboard-skill/ /app/billboard-skill/

# Create a non-root user (Claude refuses to run as root)
RUN useradd -m -s /bin/bash test_user && \
    mkdir -p /workspace && chown test_user:test_user /workspace && \
    chown -R test_user:test_user /app/billboard-skill && \
    echo 'alias claude-billboard="claude --plugin-dir /app/billboard-skill --dangerously-skip-permissions"' >> /home/test_user/.bashrc

USER test_user
WORKDIR /workspace

ENV BILLBOARD_HOST=0.0.0.0
ENV PATH="/home/test_user/.local/bin:$PATH"

ENTRYPOINT ["bash"]
