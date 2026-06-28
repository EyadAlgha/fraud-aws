import os
import aws_cdk as cdk
from config import CONFIG
from stack import FoundationStack
from stream_stack import StreamStack

app = cdk.App()
env = cdk.Environment(account=os.environ["CDK_DEFAULT_ACCOUNT"],region=os.environ.get("CDK_DEFAULT_REGION", "us-east-1"))
FoundationStack(app, "FoundationStack", config=CONFIG, env=env)
StreamStack(app, "StreamStack", config=CONFIG, env=env)
app.synth()
