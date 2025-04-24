# Configuration
PROFILE ?= Haswanth

# Check AWS CLI & credentials
check-aws:
	@echo "🔍 Checking AWS CLI credentials for profile '$(PROFILE)'..."
	@aws sts get-caller-identity --profile $(PROFILE) > /dev/null \
		&& echo "✅ Connected to AWS as: $$(aws sts get-caller-identity --profile $(PROFILE) --query 'Arn' --output text)" \
		|| (echo "❌ AWS CLI not configured or credentials invalid for profile '$(PROFILE)'" && exit 1)

# Deploy all CDK stacks
deploy:
	cdk deploy --all --require-approval never --profile $(PROFILE)

# Deploy a specific stack: make deploy-stack STACK=YourStackName
deploy-stack:
	cdk deploy $(STACK) --require-approval never --profile $(PROFILE)

# Destroy all CDK stacks
destroy:
	cdk destroy --all --force --profile $(PROFILE)

# Destroy a specific stack: make destroy-stack STACK=YourStackName
destroy-stack:
	cdk destroy $(STACK) --force --profile $(PROFILE)

# Synthesize CloudFormation template
synth:
	cdk synth --profile $(PROFILE)

# Run the Python CDK app directly (optional)
run:
	python main.py

# Clean CDK output folder
clean:
	rm -rf cdk.out
