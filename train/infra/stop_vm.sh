# Step 4. Stop billing for GPU compute after a run or an interrupted session.
# Take an explicit project, zone and instance name. Use gcloud to check status,
# stop only the named instance and report its final state. Leave disks intact.
# Check both running and already-stopped cases. Keep this usable independently
# of the training process so a crash cannot prevent manual shutdown.
