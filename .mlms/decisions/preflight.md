# Keep the completion preview read-only

A coordinator can inspect worker status and ADR coverage before committing to closure. Readiness describes the observed snapshot. It can change during or after the check.

Use the same publication validation in preview and completion. Only a locked completion with current review evidence may publish decisions. Reject changed drafts and destination conflicts even after a successful preview.

The pilot verified read-only behavior, including a held lock, and revalidation after changes for issue #3. The branch remains subject to review.
