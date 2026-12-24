# Security and privacy

Use only fictional records. Names, timestamps, images, free text and rare combinations can identify a person even if the patient ID is random. Keep real data out of this repository, demos, AI tools and bug reports.

The Docker demo uses an ephemeral database and temporary files. Its local password is visible in container logs. Browser storage and downloaded exports may outlive the container. Use a private window and remove any exports after testing. Avoid shared machines.

The standalone developer setup persists files locally. Changing model or OCR settings can cause data to leave the machine. Never reuse production credentials, databases or storage paths.

## Reporting

Use GitHub private vulnerability reporting if enabled. Otherwise open an issue titled “Private reporting channel requested” without details and wait for a private channel. Never include exploit details or private information in public issues. Include the affected version and a minimal synthetic reproduction privately.
