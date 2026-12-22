# Registry atoms v1

rules/atom.v1.schema.json defines the compiled view. The complete input row remains in source. Rule ID is the stable key. The format version and canonical sorted JSON SHA-256 without the hash field identify a revision. The registry scope pattern defines the domain. Same-pattern peers are navigational links only. Empty preconditions and consequences indicate no separate extraction. Test IDs point to registry examples, without implying executable proof.

compile_atoms rejects conflicting IDs and blank locators. retrieve accepts a school, exact ID or glossary-expanded text, optional domain and optional peer expansion. Use domain to narrow token matches. Manual source review remains necessary for interpretation conflicts. The chapter index remains separate. This compiler does not atomize all chapter prose or supply embeddings.
