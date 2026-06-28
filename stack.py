from aws_cdk import (
    Stack,
    RemovalPolicy,
    aws_ecr as ecr,
    aws_iam as iam,
    aws_s3 as s3,
    aws_sagemaker as sagemaker,

    CfnOutput
)
from constructs import Construct

class FoundationStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, config: dict, **kwargs):
        super().__init__(scope, construct_id, **kwargs)

        self.data_bucket = s3.Bucket.from_bucket_name(self, "DataBucket", config["data_bucket"]) # reference data on the S3 bucket
        self.scorer_repo = ecr.Repository(self, "ScorerRepo", repository_name=config["ecr_repo"], empty_on_delete=True, removal_policy = RemovalPolicy.DESTROY) # Creates a new ECR repository for the scorer image, with the specified name and removal policy (private Docker registry, inference container lives here)
        self.sagemaker_role = iam.Role(self, "SageMakerRole", assumed_by=iam.ServicePrincipal("sagemaker.amazonaws.com")) # Create a new IAM role for SageMaker with full access to SageMaker services

        self.data_bucket.grant_read_write(self.sagemaker_role) # grant read/write access to the bucket for the SageMaker role
        self.scorer_repo.grant_pull(self.sagemaker_role) # grant pull access to the scorer repo to fetch images

        # Custom roles
        self.sagemaker_role.add_to_policy(
            iam.PolicyStatement(
                actions=[
                    "logs:CreateLogGroup",
                    "logs:CreateLogStream",
                    "logs:PutLogEvents",
                    "logs:DescribeLogStreams"
                ],
                resources=[
                    f"arn:aws:logs:{self.region}:{self.account}:log-group:/aws/sagemaker/*"
                ],
            )
        )
        # Cloudwatch
        self.sagemaker_role.add_to_policy(
            iam.PolicyStatement(
                actions=["cloudwatch:PutMetricData"],
                resources=["*"],
                conditions={
                    "StringEquals": {
                        "cloudwatch:namespace": ["/aws/sagemaker", "AWS/SageMaker"]
                    }
                }
            )
        )

        self.model_group = sagemaker.CfnModelPackageGroup(self, "ModelGroup", model_package_group_name=config["model_group"]) # create a model group for the SageMaker model package

        CfnOutput(self, "SageMakerRoleArn", value=self.sagemaker_role.role_arn, description="The ARN of the SageMaker role") # output the ARN of the SageMaker role
        CfnOutput(self, "ScorerRepoUri", value=self.scorer_repo.repository_uri, description="The URI of the ECR repository for the scorer image") # output the URI of the ECR repository
        CfnOutput(self, "ModelGroupName", value=self.model_group.model_package_group_name, description="The name of the SageMaker model group") # output the name of the SageMaker model group
        

