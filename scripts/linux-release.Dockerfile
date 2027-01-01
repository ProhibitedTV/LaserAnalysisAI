# syntax=docker/dockerfile:1
# A separate desktop with no Python or build tools for testing the actual ZIP.
FROM debian:12-slim@sha256:3783cc01769c7b2b1b83a5c5ad96c815348e28ed7da68e2e3687004faa906251 AS desktop
RUN apt-get update && apt-get install -y --no-install-recommends xvfb xauth x11-utils \
    libgl1 libglib2.0-0 libdbus-1-3 libfontconfig1 fonts-dejavu-core libxcomposite1 \
    libxcb-image0 libxcb-shape0 libxcb-render-util0 libxcb-icccm4 libxcb-keysyms1 \
    libxcb-xinerama0 libxkbcommon-x11-0 libxcb-xkb1 \
    && rm -rf /var/lib/apt/lists/*

# Freeze both products on the oldest qualified glibc.
FROM python:3.11-slim-bookworm@sha256:239247b4474bd06f64928957080b8b3f0e6b889288c1d1c9cbe77ad489628254
ENV PIP_DISABLE_PIP_VERSION_CHECK=1 PYTHONDONTWRITEBYTECODE=1
RUN apt-get update && apt-get install -y --no-install-recommends binutils git \
    libgl1 libglib2.0-0 libdbus-1-3 libfontconfig1 fonts-dejavu-core libxcomposite1 \
    libxcb-image0 libxcb-shape0 libxcb-render-util0 libxcb-icccm4 libxcb-keysyms1 \
    libxcb-xinerama0 libxkbcommon-x11-0 libxcb-xkb1 \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt /tmp/requirements.txt
RUN python -m pip install --no-cache-dir -r /tmp/requirements.txt pyinstaller
WORKDIR /workspace
