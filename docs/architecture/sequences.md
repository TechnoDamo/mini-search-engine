# Workflow sequences

Solid arrows denote calls; dashed arrows denote responses. Yellow frames mark loops, optional steps, alternatives or transaction boundaries. Source files remain the exact contract; the figures explain implemented ownership and ordering.

## Search
![Search snapshot and optional answer](../assets/diagrams/search.svg)
## Document lifecycle
![Atomic document lifecycle](../assets/diagrams/document.svg)
## Refresh
![Refresh staging and publication](../assets/diagrams/refresh.svg)
## Cancellation
![Cancellation commit race](../assets/diagrams/cancellation.svg)
## Rebuild
![Rebuild and mutation lock](../assets/diagrams/rebuild.svg)
## Startup and shutdown
![Lifecycle](../assets/diagrams/lifecycle.svg)
## Membership
![Dynamic memberships](../assets/diagrams/membership.svg)
## Testing
![Testing workflow](../assets/diagrams/testing.svg)

Edit the SVGs directly, or regenerate them with `python scripts/generate_workflow_diagrams.py` when the implementation changes.
