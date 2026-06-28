
import os
 
CONFIG = {
    "data_bucket": os.environ["DATA_BUCKET"],
    "train_key": os.environ.get("TRAIN_KEY", "fraudTrain.csv"),
    "test_key": os.environ.get("TEST_KEY", "fraudTest.csv"),
    "ecr_repo": os.environ.get("ECR_REPO", "fraud-scorer"),
    "model_group": os.environ.get("MODEL_GROUP", "fraud-two-stage"),
    "endpoint_name": "fraud-scorer",
}