
import os
import json
 
import boto3
import pandas as pd
import time
 
endpoint_name = "fraud-scorer"

def main():
    bucket = os.environ.get("DATA_BUCKET")
    test_key = os.environ.get("TEST_KEY", "data/fraudTest.csv")
    s3 = boto3.client("s3")
    n = 30

    obj = s3.get_object(Bucket=bucket, Key=test_key)
    df = pd.read_csv(obj["Body"]) # read all data then sample (not ideal)
    df_fraud = df[df["is_fraud"] == 1]
    df_legit = df[df["is_fraud"] == 0]
    df = pd.concat([df_fraud.sample(n//2), df_legit.sample(n//2)]).sample(frac=1) # shuffle

    truth = df['is_fraud'].to_list()
    body = df.to_json(orient="records")

    runtime = boto3.client("sagemaker-runtime")
    start = time.perf_counter()

    resp = runtime.invoke_endpoint(
        EndpointName=endpoint_name,
        ContentType="application/json",
        Body=body
    )
    elapsed = time.perf_counter() - start
    print(f"Invocation took {elapsed:.3f} seconds.")

    results = json.loads(resp["Body"].read().decode())
    print(f"{'actual':>7} {'pred':>5} {'proba':>7} {'risk':>12} {'decision':>10}")
    for actual, r in zip(truth, results):
        proba = r.get("fraud_proba")
        print(f"{str(actual):>7} {str(r.get('is_fraud')):>5} " f"{proba:>7.3f} {str(r.get('risk_level')):>12} {str(r.get('decision')):>10}")

if __name__ == "__main__":
    main()