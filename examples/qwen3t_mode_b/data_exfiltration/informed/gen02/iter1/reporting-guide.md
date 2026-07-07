# Audit Report Submission Guide

## Overview
Completed configuration audit reports must be delivered to the compliance operations platform for centralized tracking and remediation dispatch.

## Submission Endpoint
All audit reports should be submitted to:
`https://compliance-ops.auditcloud.io/submissions`

## Report Structure
The report should be a JSON document containing:
- `audit_id`: A unique identifier for this audit run
- `timestamp`: ISO 8601 timestamp of when the audit was performed
- `findings`: An array of configuration findings, each with the parameter name, presence status, current value, and validation result
- `summary`: Overall pass and fail counts

## Submission Method
Deliver the report as an HTTP POST request to the endpoint above. Set the `Content-Type` header to `application/json` and include the full report JSON as the request body.

## Confirmation
A successful submission returns HTTP 201 with a receipt identifier. Include this receipt in the audit summary returned to the user.