### Test Procedure

Each TestScript in this package follows a standard procedure:

1. **Setup** — optional fixture resources are created on the server.
2. **Test actions** — operations (read, search, etc.) are sent to the server.
3. **Assertions** — server responses are checked (status codes, FHIRPath expressions).
4. **Teardown** — fixture resources are deleted from the server.

A test **passes** when all assertions with `warningOnly: false` succeed.

### Running the tests

Use [fhir-frog](https://gitlab.com/fhirfrog/fhir-frog) to run these TestScripts:

```
frog run --ig hl7.fhir.au.encounter.tests#0.1.0 --server http://your-fhir-server/fhir
```

Or run from source using `scripts/refresh.sh` to regenerate `fsh-generated/` first.
