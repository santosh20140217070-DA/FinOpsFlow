"""
01_generate_mock_data.py

Generates synthetic raw multi-cloud billing datasets for AWS and Azure inside
the local `data_raw/` directory for the FinOpsFlow pipeline.

Key responsibilities:
- Simulates daily multi-service cloud usage and spend records for AWS and Azure.
- Preserves provider-specific billing schemas for downstream FOCUS normalization.
- Injects controlled spend spikes to validate downstream anomaly detection rules.
"""
import os
import time
import numpy as np
import pandas as pd

# Generates 500,000 rows per cloud = 1,000,000 total rows
NUM_ROWS_PER_CLOUD = 500_000
OUTPUT_DIR = "data_raw"
os.makedirs(OUTPUT_DIR, exist_ok=True)

rng = np.random.default_rng(42)
dates = pd.date_range("2026-09-01", periods=90, freq="D")

# 1. Generate Mock AWS CUR Dataset
print(f"Generating {NUM_ROWS_PER_CLOUD:,} AWS CUR rows...")
t0 = time.time()

aws_dates = dates[rng.integers(0, len(dates), size=NUM_ROWS_PER_CLOUD)]
aws_accounts = np.array(["111122223333", "444455556666", "777788889999"])
aws_services = np.array(["AmazonEC2", "AmazonRDS", "AmazonS3", "AWSLambda", "AmazonCloudFront"])
aws_regions = np.array(["us-east-1", "ap-south-1", "eu-west-1"])
business_units = np.array(["Premium-SaaS", "Core-Platform", "Data-Science", "Shared-Infra"])

svc_col = rng.choice(aws_services, size=NUM_ROWS_PER_CLOUD, p=[0.40, 0.25, 0.15, 0.12, 0.08])
bu_col = rng.choice(business_units, size=NUM_ROWS_PER_CLOUD, p=[0.35, 0.30, 0.20, 0.15])
usage_amt = np.round(rng.uniform(0.5, 24.0, size=NUM_ROWS_PER_CLOUD), 3)
base_cost = np.round(usage_amt * rng.uniform(0.05, 0.45, size=NUM_ROWS_PER_CLOUD), 4)

# Inject ~40% cost spike on Tuesday, 2026-11-17 for Premium-SaaS EC2
spike_mask = (aws_dates == "2026-11-17") & (svc_col == "AmazonEC2") & (bu_col == "Premium-SaaS")
unblended_cost = np.where(spike_mask, np.round(base_cost * 1.42, 4), base_cost)

aws_df = pd.DataFrame({
    "identity/LineItemId": [f"aws-{i:08d}" for i in range(NUM_ROWS_PER_CLOUD)],
    "bill/BillingAccountId": rng.choice(aws_accounts, size=NUM_ROWS_PER_CLOUD),
    "lineItem/UsageStartDate": aws_dates.strftime("%Y-%m-%dT00:00:00Z"),
    "lineItem/UsageEndDate": (aws_dates + pd.Timedelta(days=1)).strftime("%Y-%m-%dT00:00:00Z"),
    "lineItem/ProductCode": svc_col,
    "product/region": rng.choice(aws_regions, size=NUM_ROWS_PER_CLOUD),
    "lineItem/ResourceId": [f"i-0{r:07x}" for r in rng.integers(1, 5000, size=NUM_ROWS_PER_CLOUD)],
    "lineItem/UsageAmount": usage_amt,
    "lineItem/UnblendedCost": unblended_cost,
    "lineItem/CurrencyCode": "USD",
    "resourceTags/user:BusinessUnit": bu_col,
})

aws_path = os.path.join(OUTPUT_DIR, "aws_cur_raw.csv")
aws_df.to_csv(aws_path, index=False)
print(f"Saved {aws_path} ({os.path.getsize(aws_path) / (1024 * 1024):.1f} MB) in {time.time() - t0:.1f}s")

# 2. Generate Mock Azure Billing Dataset
print(f"\nGenerating {NUM_ROWS_PER_CLOUD:,} Azure Billing rows...")
t1 = time.time()

az_dates = dates[rng.integers(0, len(dates), size=NUM_ROWS_PER_CLOUD)]
az_subs = np.array(["sub-prod-01", "sub-stage-02", "sub-analytics-03"])
az_services = np.array(["Virtual Machines", "SQL Database", "Storage", "Azure Functions", "Bandwidth"])
az_regions = np.array(["eastus", "centralindia", "westeurope"])

az_svc_col = rng.choice(az_services, size=NUM_ROWS_PER_CLOUD, p=[0.40, 0.25, 0.15, 0.12, 0.08])
az_bu_col = rng.choice(business_units, size=NUM_ROWS_PER_CLOUD, p=[0.35, 0.30, 0.20, 0.15])
az_qty = np.round(rng.uniform(0.5, 24.0, size=NUM_ROWS_PER_CLOUD), 3)
az_base_cost = np.round(az_qty * rng.uniform(0.05, 0.45, size=NUM_ROWS_PER_CLOUD), 4)

az_spike_mask = (az_dates == "2026-11-17") & (az_svc_col == "Virtual Machines") & (az_bu_col == "Premium-SaaS")
az_cost = np.where(az_spike_mask, np.round(az_base_cost * 1.40, 4), az_base_cost)

az_df = pd.DataFrame({
    "SubscriptionId": rng.choice(az_subs, size=NUM_ROWS_PER_CLOUD),
    "Date": az_dates.strftime("%Y-%m-%d"),
    "MeterCategory": az_svc_col,
    "ResourceLocation": rng.choice(az_regions, size=NUM_ROWS_PER_CLOUD),
    "ResourceId": [f"/subscriptions/vm-{r:05d}" for r in rng.integers(1, 5000, size=NUM_ROWS_PER_CLOUD)],
    "Quantity": az_qty,
    "CostInBillingCurrency": az_cost,
    "BillingCurrencyCode": "USD",
    "Tags_BusinessUnit": az_bu_col,
})

az_path = os.path.join(OUTPUT_DIR, "azure_billing_raw.csv")
az_df.to_csv(az_path, index=False)
print(f"Saved {az_path} ({os.path.getsize(az_path) / (1024 * 1024):.1f} MB) in {time.time() - t1:.1f}s")

print("\nDone! Both raw cloud billing datasets are ready in data_raw/.")
