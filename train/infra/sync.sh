# Step 4. Transfer one experiment between local runs/ and a GCS prefix.
# Use gcloud storage with explicit direction, bucket and experiment ID.
# Upload batch records and checkpoint files before their completion manifests.
# Exclude credentials and virtual environments. Never delete remote objects.
# Check a dry run and a round trip using a temporary test prefix.
