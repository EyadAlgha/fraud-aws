#!/usr/bin/env bash
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
cd "$here"

region="${CDK_DEFAULT_REGION:-us-east-1}"
account="$(aws sts get-caller-identity --query Account --output text)"
repo="fraud-scorer"
tag="latest"
target="${account}.dkr.ecr.${region}.amazonaws.com/${repo}:${tag}"

model_src="${MODEL_SRC:-$(cd "$here/../../analyzing-fraud-credit-card-transactions" && pwd)}"

echo "assembling code/ from ${model_src}"
rm -rf code && mkdir -p code
for m in config.py preprocessing.py clustering.py inference.py; do
    cp "${model_src}/${m}" code/
done
cp predictor.py serve code/

echo "target: ${target}"
aws ecr get-login-password --region "$region" | docker login --username AWS --password-stdin "${account}.dkr.ecr.${region}.amazonaws.com"

# --provenance=false is required to avoid manifest issues
docker build --provenance=false -t "$target" .
docker push "$target"

echo "pushed: ${target}"