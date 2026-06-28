import boto3
import sagemaker
from sagemaker import ModelPackage
from sagemaker.serverless import ServerlessInferenceConfig

endpoint_name = "fraud-scorer"
model_group = "fraud-two-stage"


def stack_output(key, stack="FoundationStack"):
    cf = boto3.client("cloudformation")
    outputs = cf.describe_stacks(StackName=stack)["Stacks"][0]["Outputs"]
    for output in outputs:
        if output["OutputKey"] == key:
            return output["OutputValue"]
    return KeyError(f"Output key {key} not found in stack {stack}")

def latest_approved(group):
    sm = boto3.client("sagemaker")
    summaries = sm.list_model_packages(
        ModelPackageGroupName=group,
        ModelApprovalStatus="Approved",
        SortBy="CreationTime",
        SortOrder="Descending",
        MaxResults=1
    )["ModelPackageSummaryList"]
    
    if not summaries:
        raise RuntimeError(f"no approved package in {group}")
    return summaries[0]["ModelPackageArn"]

def main():
    role = stack_output("SageMakerRoleArn")
    arn = latest_approved(model_group)

    session = sagemaker.Session()
    print(f"deploying approved package: {arn}")

    model = ModelPackage(
        role=role,
        model_package_arn=arn,
        sagemaker_session=session
    )

    model.deploy(
        serverless_inference_config=ServerlessInferenceConfig(
            memory_size_in_mb=4096,
            max_concurrency=5
        ),
        endpoint_name=endpoint_name
    )
    print(f'endpoint InService: {endpoint_name}')

if __name__ == "__main__":
    main()