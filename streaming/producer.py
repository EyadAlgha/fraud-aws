import os
import time

import boto3
import pandas as pd

STREAM_NAME = "fraud-txn-stream"


def main():
    bucket = os.environ["DATA_BUCKET"]
    test_key = os.environ.get("TEST_KEY", "fraudTest.csv")
    delay = float(os.environ.get("DELAY", "0.5"))

    s3 = boto3.client("s3")
    obj = s3.get_object(Bucket=bucket, Key=test_key)
    df = pd.read_csv(obj["Body"]).sample(20)

    kinesis = boto3.client("kinesis")
    for _, row in df.iterrows():
        kinesis.put_record(
            StreamName=STREAM_NAME,
            Data=row.to_json(),
            PartitionKey=str(row.get("trans_num", "txn")),
        )
        print("sent:", row.get("trans_num"))
        time.sleep(delay)


if __name__ == "__main__":
    main()