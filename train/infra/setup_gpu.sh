# Step 4. Prepare the rented VM for policy.server and trainer.update.
# Use nvidia-smi to verify the driver, then uv to install pinned, compatible
# serving and training environments. Cache the chosen Qwen revision on disk.
# Report versions and available GPU memory. Check one short generation and
# confirm a second setup run can reuse the environments and weights.
