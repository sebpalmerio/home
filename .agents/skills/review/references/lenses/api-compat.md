# Lens: api-compat

Do objects and callers that worked before the change still work after it? Apply it when CRD types, CRD YAML or
exported Go API change.

- Storage version and conversion: a changed storage version, a version removed while `status.storedVersions` may
  still list it, a field lost in a conversion round trip.
- New required fields: stored objects and existing manifests don't have them. Look for a default or an optional field.
- Tightened validation (CEL rules, enums, patterns, bounds): ratcheting only spares unchanged values, and only where
  the API server supports it. Look for rules that escape it, such as one on a parent whose other fields change, or
  checks in a webhook or controller. An old object must still accept a status patch or finalizer removal.
- Exported Go API: removed or renamed identifiers, changed signatures or JSON tags, methods added to an interface that
  callers implement.
- Require a test that creates objects under the old CRD, installs the new one, then reads, updates and patches the
  status of those objects. envtest is enough. If a CRD changed and the test is missing, report that as a finding.
