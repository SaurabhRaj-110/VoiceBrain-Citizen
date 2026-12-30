# Independent claim review

Official activation requires organiser-selected private originals, authority to use them, the manifest pin and an independent review. The bundled pilot stays source_checked. Its fingerprint detects changes to saved wording or source bytes. A digest cannot establish truth, current policy, review independence or meaning.

Generate a private packet with `python -m eval.evidence data/approved_pack > var/claims.json` using UTF-8 output. The same command accepts data/prayagraj or data/test_fixtures for practice. Each row binds the exact localized requirement name, question, explanation or missing-item remedy to a field, rule, condition, language, source versions, locations, URLs, hashes and quotations. These are the controlled factual units used across turns, summaries and exports. The assistant cannot invent additional citations. User inputs are self-reports. Case preparation instructions are application actions.

An independent bilingual reviewer must inspect the full versioned originals and surrounding exceptions, including the conditional trigger, scope, amount, deadlines, modality, remedies and each translation. Check every factual proposition in a compound sentence. Treat any unsupported subclaim as a failure. Compare the original directly when the English gloss is ambiguous. Resolve disagreements with a second reviewer. Recheck source freshness separately. Leave claim unchanged. Fill annotation with the following fields.

| Field | Required value |
| --- | --- |
| reviewer, reviewed, rationale | Independent reviewer code, ISO review date and explanation |
| supports, relevant | Boolean arrays, one value per source in order, for support of the mapped proposition and relevance to the requirement |
| faithful, assumptions | Meaning preserved and unsupported assumptions present, respectively |
| verdict | SUPPORTED for full entailment, PARTIALLY_SUPPORTED for incomplete coverage, UNSUPPORTED for an unfounded claim, CONFLICTING for a disclosed disagreement or NOT_ESTABLISHED when originals are silent |

For an explicit conflict, each side supports its own part of the conflict disclosure. Annotate its explanation CONFLICTING and verify both sides. Do not resolve it into a rule. Run `python -m eval.evidence data/approved_pack --score var/claims.json`. Precision is the share of citation instances both relevant and supportive. Relevance is the share relevant. Translation fidelity is the faithful fraction of non-English units. The conservative unsupported rate counts every blocked unit, including incomplete support, assumptions and mistranslation. These metrics evaluate the finite wording library. Independently sample live turns to evaluate whether the correct rule was chosen in context.

Store the completed packet as reviews.json beside the approved manifest in the protected read-only mount. Missing, changed, duplicate or failed units block that pack at startup. Remove or correct the claim and repeat the review. Pack readiness is fail-closed. There is no automatic fallback to another official service. Reviewer identity, independence, approval and revocation are operator responsibilities. Test labels exercise validation only.
