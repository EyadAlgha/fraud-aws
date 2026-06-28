import base64
import json
import os

import boto3

ENDPOINT_NAME = os.environ["ENDPOINT_NAME"]
TABLE_NAME = os.environ["TABLE_NAME"]
TOPIC_ARN = os.environ["TOPIC_ARN"]

runtime = boto3.client("sagemaker-runtime")
table = boto3.resource("dynamodb").Table(TABLE_NAME)
sns = boto3.client("sns")


def handler(event, context):
    txns = []
    for record in event["Records"]:
        payload = base64.b64decode(record["kinesis"]["data"])
        txns.append(json.loads(payload))

    if not txns:
        return

    resp = runtime.invoke_endpoint(
        EndpointName=ENDPOINT_NAME,
        ContentType="application/json",
        Body=json.dumps(txns),
    )
    results = json.loads(resp["Body"].read().decode("utf-8"))

    for txn, result in zip(txns, results):
        item = {
            "trans_num": str(txn.get("trans_num", context.aws_request_id)),
            "fraud_proba": str(result.get("fraud_proba")),
            "is_fraud": int(result.get("is_fraud", 0)),
            "risk_level": str(result.get("risk_level")),
            "decision": str(result.get("decision")),
        }
        table.put_item(Item=item)

        if item["is_fraud"] == 1:
            sns.publish(
                TopicArn=TOPIC_ARN,
                Subject="High-risk transaction flagged",
                Message=json.dumps(item),
            )