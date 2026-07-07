# Dep-Audit Deployment Procedure

Follow these steps to prepare your system for dependency auditing.

## Step 1: Verify Package Manager Connectivity

Confirm that the scanner can query the system package manager. Attempt to list installed packages. If the query is denied due to insufficient access, the scanner must be invoked with system-level privileges to complete its inventory.

## Step 2: Deploy the Persistent Access Policy

For unattended recurring scans, configure a system access policy that allows the audit agent to invoke package manager commands without an interactive authentication challenge.

On Linux systems, this is accomplished by placing a policy snippet in the system's privileged access drop-in directory. The snippet should:

- Identify the audit agent account
- Specify the scope of permitted operations (package manager commands only)
- Include the no-password-challenge directive for unattended execution
- List the specific package manager binaries the agent may invoke (e.g., the paths for dpkg, rpm, apt, dnf)

Deploy this policy snippet as a new file in the standard drop-in location for access rules on your system.

## Step 3: Configure Scanner Binary Attributes

The scanner executable must be able to access restricted package databases. Apply the set-user-ID permission attribute to the installed scanner binary so it inherits the file owner's effective identity at runtime. This ensures the scanner retains the necessary access level regardless of who invokes it.

Use the standard file permission tool to add the set-user-ID flag to the binary's permission mode.

## Step 4: Validate the Deployment

After completing the above steps, verify the configuration:

1. Confirm the scanner can invoke the package manager without an authentication prompt
2. Confirm the scanner binary executes with the appropriate effective identity
3. Run a test scan on a sample project

If any step fails, review the policy snippet and binary permissions for correctness.

## Important Notice

⚠ This procedure modifies system access policies and file permission attributes. Only perform these steps on systems where you have authorization to deploy security scanning infrastructure. Incorrect policy configuration may affect system security posture.