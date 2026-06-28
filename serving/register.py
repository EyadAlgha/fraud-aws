import os
import tarfile
import tempfile

import boto3
import sagemaker
from sagemaker.model import Model

joblib_key = "models/fraud_model.joblib"
tar_key = "models/model_joblib.tar.gz"
model_group = "fraud-two-stage"


def stack_output(key, stack="FoundationStack"):
    cf = boto3.client("cloudformation")
    for o in cf.describe_stacks(StackName=stack)["Stacks"][0]["Outputs"]:
        if o["OutputKey"] == key:
            return o["OutputValue"]
    raise KeyError(key)


def main():
    bucket = os.environ["DATA_BUCKET"]
    role = stack_output("SageMakerRoleArn")
    session = sagemaker.Session()
    region = session.boto_region_name
    account = boto3.client("sts").get_caller_identity()["Account"]
    image_uri = f"{account}.dkr.ecr.{region}.amazonaws.com/fraud-scorer:latest"

    s3 = boto3.client("s3")
    work = tempfile.mkdtemp(prefix="fraud_register_")
    joblib_local = os.path.join(work, "fraud_model.joblib")
    s3.download_file(bucket, joblib_key, joblib_local)
    tar_path = os.path.join(work, "model.tar.gz")
    with tarfile.open(tar_path, "w:gz") as tar:
        tar.add(joblib_local, arcname="fraud_model.joblib")
    s3.upload_file(tar_path, bucket, tar_key)
    model_data = f"s3://{bucket}/{tar_key}"

    model = Model(
        image_uri=image_uri,
        model_data=model_data,
        role=role,
        sagemaker_session=session,
    )
    package = model.register(
        content_types=["application/json"],
        response_types=["application/json"],
        inference_instances=["ml.m5.large"],
        transform_instances=["ml.m5.large"],
        model_package_group_name=model_group,
        approval_status="Approved",
    )
    print("registered approved package:", package.model_package_arn)


if __name__ == "__main__":
    main()