FROM python:3.12-slim
RUN apt-get update && apt-get install -y git just \
    && pip install uv
WORKDIR /inlet
# .dockerignore lists .env and secrets/, so they never enter the image
COPY . .
RUN just setup            # deps + seed data baked in
# `gh` and other CLIs the agent needs, installed here
CMD ["bash"]
