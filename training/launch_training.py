import os, shutil, tempfile
import boto3
from sagemaker.sklearn.estimator import SKLearn
from sagemaker.processing import FrameworkProcessor, ProcessingInput, ProcessingOutput

MODULES = [
    "config.py",
    "data.py",
    "preprocessing.py",
    "modeling.py",
    "clustering.py",
    "inference.py",
    "train.py"
]

def stack_output(key, stack="FoundationStack"):
    cf = boto3.client("cloudformation")
    outputs = cf.describe_stacks(StackName=stack)["Stacks"][0]["Outputs"]
    for output in outputs:
        if output["OutputKey"] == key:
            return output["OutputValue"]
    return KeyError(f"Output key {key} not found in stack {stack}")

def build_source_dir(model_src, here):
    build = tempfile.mkdtemp(prefix='fraud_train_')
    for module in MODULES:
        shutil.copy(os.path.join(model_src, module), build)
    shutil.copy(os.path.join(here, "sm_train.py"), build)
    shutil.copy(os.path.join(here, "requirements.txt"), build)
    return build

def main():
    here = os.path.dirname(os.path.abspath(__file__))
    default_model_src = os.path.abspath(os.path.join(here, "..", "..", "analyzing-fraud-credit-card-transactions"))
    model_src = os.environ.get("MODEL_SRC", default_model_src)
    if not os.path.isdir(model_src):
        raise ValueError(f"MODEL_SRC {model_src} is not a directory")
    
    bucket = os.environ.get("DATA_BUCKET")
    train_key = os.environ.get("TRAIN_KEY", "data/fraudTrain.csv")
    role = stack_output("SageMakerRoleArn")
    source_dir = build_source_dir(model_src, here)

    metric_defs = [
        {"Name": "test:precision", "Regex": r"Precision/Recall/F1: ([0-9.]+)"},
        {"Name": "test:recall", "Regex": r"Precision/Recall/F1: [0-9.]+ / ([0-9.]+)"},
        {"Name": "test:f1", "Regex": r"Precision/Recall/F1: [0-9.]+ / [0-9.]+ / ([0-9.]+)"},
        {"Name": "train:silhouette", "Regex": r"Train silhouette: ([0-9.]+)"},
    ]

    # No Service Quotas >:|
    # estimator = SKLearn(
    #     entry_point="sm_train.py",
    #     source_dir=source_dir,
    #     role=role,
    #     instance_count=1,
    #     instance_type="ml.t3.large",
    #     framework_version="1.2-1",
    #     py_version="py3",
    #     base_job_name="fraud-train",
    #     metric_definitions=metric_defs,
    #     output_path=f"s3://{bucket}/models"
    # )
    # estimator.fit({"train": TrainingInput(f"s3://{bucket}/{train_key}")})

    processor = FrameworkProcessor(
        estimator_cls=SKLearn,
        framework_version="1.4-2", # Update framework from 1.2-1
        role=role,
        instance_count=1,
        instance_type="ml.t3.large",
        base_job_name="fraud-train",
    )

    processor.run(
            code="sm_train.py",
            source_dir=source_dir,
            inputs=[
                ProcessingInput(
                    source=f"s3://{bucket}/{train_key}",
                    destination="/opt/ml/processing/input",
                )
            ],
            outputs=[
                ProcessingOutput(
                    source="/opt/ml/processing/output",
                    destination=f"s3://{bucket}/models",
                )
            ],
        )

    print(f"model bundle uploaded to s3://{bucket}/models/fraud_model.joblib")

if __name__ == "__main__":
    main()

