# Step 4. Plan a single Compute Engine A100 VM for inference and training.
# Inputs include project, zone, machine type, disk size and service account.
# Use gcloud to check quota and existing instances before provisioning.
# Return the VM name and zone for setup_gpu.sh and stop_vm.sh.
# Test with a dry run and verify an automatic shutdown deadline is configured.
