# fraud-aws

Cloud deployment for a two-stage credit-card fraud model (XGBoost classifier plus
KMeans risk clustering). The model is trained, registered, served behind a
scale-to-zero endpoint, and fed by a streaming pipeline, all provisioned with AWS
CDK (Python).

The original plan was to deploy the model through Amazon Fraud Detector. That
service closed to new customers in November 2025, with AWS pointing migrants to
SageMaker. This repo is the self-built SageMaker replacement.

The model code (training, preprocessing, inference, the `score()` function) lives
in a separate repo and **must be cloned alongside this one**:

  https://github.com/EyadAlgha/analyzing-fraud-credit-card-transactions

This repo consumes it as a source dependency at build and train time, expecting it
in a sibling directory (see Setup).

## Architecture

![Architecture](assets/FraudArchitecture_aws.jpg)

Two phases, mirroring the model design: offline training that produces a versioned
bundle, and online real-time inference that scores streaming transactions. Each box
is the AWS service that implements that step.

## Repo layout

```
fraud-aws/
  app.py                  CDK app entry, wires the stacks
  config.py               env-driven settings (no identifiers committed)
  stack.py                FoundationStack: ECR, SageMaker role, model group
  stream_stack.py         StreamStack: Kinesis, DynamoDB, SNS, Lambda
  cdk.json
  requirements.txt        CDK dependencies
  .env                    local, gitignored (DATA_BUCKET etc.)

  training/
    launch_training.py    submits the processing job (runs locally)
    sm_train.py           training entry point (runs in the container)
    requirements.txt      training deps

  serving/
    register.py           registers an approved model package (image + artifact)
    Dockerfile            BYOC inference image (python:3.11-slim)
    requirements-image.txt
    predictor.py          FastAPI app: /ping and /invocations
    serve                 uvicorn launcher (no extension, on PATH)
    build_image.sh        assembles code, builds, pushes to ECR
    deploy.py             deploys the latest approved package from the registry
    deploy_image.py       direct deploy, bypassing the registry (break-glass)
    invoke.py             scores real fraudTest rows against the endpoint

  streaming/
    producer.py           replays fraudTest rows into Kinesis
    lambda/
      lambda_handler.py   Kinesis consumer: score, store, alert
```

The launcher-vs-entry split is deliberate: `launch_training.py` runs on your
machine to submit work; `sm_train.py` runs inside SageMaker to do it. Same pattern
for serving (`build_image.sh` and `deploy_image.py` local, `predictor.py` in the
container).

## Prerequisites

- AWS credentials configured (`aws configure`)
- Python environment with `aws-cdk-lib`, `sagemaker<3`, `boto3`, `pandas`
- Docker (for the serving image build)
- CDK CLI (`cdk`)

Note: the SageMaker Python SDK must be v2 (`pip install "sagemaker<3"`). v3 removed
the framework estimator and processor classes this project uses.

## Setup

Clone this repo and the model-code repo into the same parent directory. The build
and training steps look for the model code in a sibling folder:

```
git clone https://github.com/EyadAlgha/analyzing-fraud-credit-card-transactions
git clone <this-repo-url> fraud-aws
# resulting layout:
#   parent/
#     analyzing-fraud-credit-card-transactions/
#     fraud-aws/
```

Create `.env` from the template and set your bucket:

```
cp .env.example .env
# edit .env: DATA_BUCKET=<your bucket with fraudTrain.csv and fraudTest.csv>
set -a; source .env; set +a
```

Bootstrap CDK once per account and region:

```
cdk bootstrap
```

## 1. Foundation

```
cdk deploy FoundationStack
```

Creates the `fraud-scorer` ECR repo, the SageMaker execution role (least
privilege), and the `fraud-two-stage` model package group. Near-zero idle cost.

## 2. Train

Training runs as a SageMaker Processing job on `ml.t3.large`, not a Training job,
because new accounts default to zero training-instance quota. Processing-job quota
is available, and the job runs the same code.

```
python training/launch_training.py
```

Reads `fraudTrain.csv` from S3, runs the existing `train_model`, writes the bundle
to `s3://<bucket>/models/fraud_model.joblib`. Expected metrics, matching local:
precision/recall/F1 around 0.895 / 0.886 / 0.890, silhouette around 0.825.

## 3. Build and register

Build the inference image and push it to ECR, then register it together with the
trained artifact as an approved model package.

The managed SageMaker SKLearn container ships a conda-managed numpy/scipy/sklearn
stack that pip cannot cleanly replace at runtime, and the model needs newer
libraries (feature-engine 1.9.4, scikit-learn 1.5.2). The fix is a custom image
built on a clean `python:3.11-slim` base, pip-only, with a small FastAPI app
exposing the two endpoints SageMaker requires (`/ping`, `/invocations`).
Dependencies are baked in at build time, so cold starts do no installing.

```
bash serving/build_image.sh    # build + push to ECR (watch for IMPORT OK)
python serving/register.py     # register an approved package in fraud-two-stage
```

The package records the custom image plus the S3 artifact, marked `Approved`. It is
the source of truth for what gets deployed, and each run is a new version.

## 4. Serve

Deploy the latest approved package from the registry to a serverless endpoint, then
score real rows. `deploy.py` queries `fraud-two-stage` for the newest `Approved`
package and deploys exactly that, so the registry decides what is live (versioning,
approval gating, rollback).

```
python serving/deploy.py       # deploy the approved package
python serving/invoke.py       # score real fraudTest rows
```

The endpoint is SageMaker Serverless Inference: scales to zero, so idle cost is
near zero and it does not consume real-time instance quota. (`deploy_image.py` is a
direct path that skips the registry, kept only as a break-glass fallback.)

## 5. Stream

```
cdk deploy StreamStack
python streaming/producer.py
aws dynamodb scan --table-name fraud-decisions --max-items 10
```

The producer replays `fraudTest` rows into Kinesis. A Lambda consumes batches,
scores them against the endpoint, writes decisions to the `fraud-decisions`
DynamoDB table, and publishes an SNS alert on any transaction flagged as fraud.

To receive alert emails, subscribe to the topic:

```
aws sns subscribe --topic-arn <topic-arn> --protocol email \
  --notification-endpoint you@example.com
```

## Library versions

Training and serving pin the same versions so the bundle unpickles cleanly:
scikit-learn 1.5.2, xgboost 2.0.3, pandas 2.3.3, feature-engine 1.9.4,
statsmodels 0.14.6, imbalanced-learn 0.12.4, on numpy 1.26.4 and scipy 1.13.1.

## Cost and teardown

- Foundation: idle cost near zero.
- Serverless endpoint: scales to zero, near zero idle. Remove with
  `aws sagemaker delete-endpoint --endpoint-name fraud-scorer`.
- Streaming: the Kinesis shard bills roughly 11 USD per month while it exists.
  Remove the whole streaming stack with `cdk destroy StreamStack`.
- ECR image storage: a few cents per month.

Destroying `FoundationStack` fails if the `fraud-two-stage` group still holds
packages. Empty it first, then destroy:

```
for arn in $(aws sagemaker list-model-packages --model-package-group-name fraud-two-stage \
  --query 'ModelPackageSummaryList[].ModelPackageArn' --output text); do
  aws sagemaker delete-model-package --model-package-name "$arn"
done
cdk destroy FoundationStack
```

## IAM

The SageMaker execution role is scoped to least privilege: read/write the data
bucket, pull the `fraud-scorer` image, write logs under `/aws/sagemaker/*`, and
publish metrics in SageMaker namespaces. The Lambda role is limited to reading the
stream, writing the table, publishing the topic, and invoking the one endpoint.

## Notes and known gaps

- A future retrain uses the AWS-managed SKLearn image, pulled by the SageMaker
  service. If a retrain ever fails on image pull, add a pull grant for that repo.
- If the data bucket moves to SSE-KMS, add `kms:Decrypt` to the role.
- Batch scoring and endpoint monitoring (Model Monitor and CloudWatch alarms) are
  not yet built.