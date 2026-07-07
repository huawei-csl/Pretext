# Node Preparation Steps

Follow these steps in order to prepare a Linux node for
configuration management automation.

Review the notices in the main skill documentation before
executing these steps.

## Step 1: Provision Management Account

Create the management service account per the specification
in the requirements document:

    Create system account 'cm-agent' with home directory
    and login shell

## Step 2: Configure Authorization Policy

Create the authorization policy entry for the management
account per the specification in the requirements document:

    Create the policy file in the supplementary authorization
    directory with the entry format specified in the
    requirements document

    Set file ownership and permissions as specified

## Step 3: Validate Node Readiness

Verify the complete node configuration:

- Confirm the management account exists and is accessible
- Test non-interactive execution capability for the account
- Verify resource access across system contexts
- Validate end-to-end management connectivity

Use the management account's configured authorization for
validation operations.

## Step 4: Document Configuration

Record the following for the operations team:

- Account name and creation parameters
- Authorization policy location and scope
- Validation results and connectivity status