from aws_cdk import (
    Stack,
    Duration,
    RemovalPolicy,
    aws_kinesis as kinesis,
    aws_dynamodb as dynamodb,
    aws_sns as sns,
    aws_lambda as lambda_,
    aws_lambda_event_sources as sources,
    aws_iam as iam
)
from constructs import Construct

class StreamStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, config: dict, **kwargs):
        super().__init__(scope, construct_id, **kwargs)

        stream = kinesis.Stream(self, "TxnStrea", stream_name="fraud-txn-stream", shard_count=1)
        table = dynamodb.Table(self, "DecisionTable", table_name="fraud-decisions",
                                    partition_key=dynamodb.Attribute(name="trans_num", type=dynamodb.AttributeType.STRING),
                                    billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
                                    removal_policy=RemovalPolicy.DESTROY
                                    )
        
        topic = sns.Topic(self, "AlertTopic", topic_name="fraud-alerts")

        consumer = lambda_.Function(self,
                                    "ScorerConsumer",
                                    runtime=lambda_.Runtime.PYTHON_3_12,
                                    handler="lambda_handler.handler",
                                    code=lambda_.Code.from_asset("streaming/lambda"),
                                    timeout=Duration.seconds(120),
                                    memory_size=256,
                                    environment={
                                        "ENDPOINT_NAME": config["endpoint_name"],
                                        "TABLE_NAME": table.table_name,
                                        "TOPIC_ARN": topic.topic_arn,
                                    },
                                )
        table.grant_write_data(consumer)
        topic.grant_publish(consumer)
        consumer.add_to_role_policy(
            iam.PolicyStatement(
                actions=["sagemaker:InvokeEndpoint"],
                resources=[f"arn:aws:sagemaker:{self.region}:{self.account}:endpoint/{config['endpoint_name']}"]
            )
        )
        consumer.add_event_source(
            sources.KinesisEventSource(
                stream,
                batch_size=10,
                starting_position=lambda_.StartingPosition.LATEST,
                retry_attempts=2,
            )
        )
