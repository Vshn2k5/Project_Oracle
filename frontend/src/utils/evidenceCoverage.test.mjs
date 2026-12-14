import test from 'node:test';
import assert from 'node:assert/strict';
import {
  buildDocumentPageUrl,
  formatPageLabel,
  isValidDocumentPage,
  normalizeEvidenceCoverage,
  resolveItemBadge,
} from './evidenceCoverage.ts';

test('1. missing / undefined evidence_coverage degrades conservatively without crashing', () => {
  const norm = normalizeEvidenceCoverage(undefined);
  assert.equal(norm.available, false);
  assert.equal(norm.conclusionReadiness, 'insufficient_do_not_conclude');
  assert.equal(norm.isSafeForAffirmativeConclusion, false);
  const badge = resolveItemBadge('C1', 'chunk', norm);
  assert.equal(badge?.label, 'Background Only');
});

test('2. null evidence_coverage degrades conservatively without crashing', () => {
  const norm = normalizeEvidenceCoverage(null);
  assert.equal(norm.available, false);
  assert.equal(norm.conclusionReadiness, 'insufficient_do_not_conclude');
  assert.equal(norm.isSafeForAffirmativeConclusion, false);
});

test('3. empty object {} evidence_coverage is treated as unavailable and unsafe', () => {
  const norm = normalizeEvidenceCoverage({});
  assert.equal(norm.available, false);
  assert.equal(norm.emptyObject, true);
  assert.equal(norm.conclusionReadiness, 'insufficient_do_not_conclude');
  assert.equal(norm.isSafeForAffirmativeConclusion, false);
});

test('4. missing arrays do not throw runtime errors', () => {
  const norm = normalizeEvidenceCoverage({
    coverage_status: 'partial',
    applicability_summary: 'Partial summary',
  });
  assert.equal(norm.available, true);
  assert.deepEqual(norm.applicableEvidenceIds, []);
  assert.deepEqual(norm.applicableChunkIds, []);
  assert.deepEqual(norm.backgroundEvidenceIds, []);
  assert.deepEqual(norm.backgroundChunkIds, []);
  assert.deepEqual(norm.missingRequirements, []);
  assert.equal(norm.isSafeForAffirmativeConclusion, false);
});

test('5. unsupported status values never get treated as ready_for_synthesis', () => {
  const norm = normalizeEvidenceCoverage({
    coverage_status: 'invented_status',
    conclusion_readiness: 'invented_readiness',
    applicable_chunk_ids: ['C1'],
  });
  assert.equal(norm.knownCoverageStatus, false);
  assert.equal(norm.coverageStatus, 'unsupported:invented_status');
  assert.equal(norm.conclusionReadiness, 'insufficient_do_not_conclude');
  assert.equal(norm.isSafeForAffirmativeConclusion, false);
  assert.equal(resolveItemBadge('C1', 'chunk', norm)?.label, 'Partial / Scope-Limited');
});

test('6. partial coverage never renders global Supporting as full factual proof', () => {
  const norm = normalizeEvidenceCoverage({
    coverage_status: 'partial',
    retrieval_execution_status: 'completed',
    conclusion_readiness: 'insufficient_do_not_conclude',
    applicable_evidence_ids: ['EV-1'],
    applicable_chunk_ids: ['C-1'],
    background_chunk_ids: ['C-BG'],
    missing_requirements: ['financial_scope:approved_allocation'],
    evidence_role_map: {
      'EV-1': {
        record_type: 'evidence',
        role: 'supporting',
        covered_dimensions: ['geographic_scope', 'target_entity'],
        partial_dimensions: ['financial_scope'],
        mismatched_or_unestablished_dimensions: [],
      },
      'C-BG': {
        record_type: 'chunk',
        role: 'background_only',
        covered_dimensions: [],
        partial_dimensions: [],
        mismatched_or_unestablished_dimensions: ['temporal_scope'],
      },
    },
  });
  assert.equal(norm.isSafeForAffirmativeConclusion, false);
  assert.equal(resolveItemBadge('EV-1', 'evidence', norm)?.label, 'Partial / Scope-Limited');
  assert.equal(resolveItemBadge('C-BG', 'chunk', norm)?.label, 'Background Only');
});

test('7. conflicting evidence forces conflict_unresolved_do_not_conclude and conflict flag', () => {
  const norm = normalizeEvidenceCoverage({
    coverage_status: 'conflicting_evidence',
    recommended_retrieval_status: 'success',
    retrieval_execution_status: 'completed',
    conclusion_readiness: 'conflict_unresolved_do_not_conclude',
    potential_conflict_detected: true,
    applicable_evidence_ids: ['EV-POS', 'EV-NEG'],
  });
  assert.equal(norm.hasConflict, true);
  assert.equal(norm.isSafeForAffirmativeConclusion, false);
  assert.equal(resolveItemBadge('EV-POS', 'evidence', norm)?.label, 'Partial / Scope-Limited');
});

test('8. service-degraded outcomes propagate service_degraded_do_not_conclude', () => {
  for (const cov of ['unavailable_database', 'degraded_no_candidates']) {
    const norm = normalizeEvidenceCoverage({
      coverage_status: cov,
      retrieval_execution_status: cov === 'unavailable_database' ? 'failed' : 'degraded',
      conclusion_readiness: 'service_degraded_do_not_conclude',
      component_degraded: true,
    });
    assert.equal(norm.hasServiceDegradation, true);
    assert.equal(norm.conclusionReadiness, 'service_degraded_do_not_conclude');
    assert.equal(norm.isSafeForAffirmativeConclusion, false);
  }
});

test('9. historical evidence supporting only some requirements marks Partial / Scope-Limited', () => {
  const norm = normalizeEvidenceCoverage({
    coverage_status: 'partial',
    conclusion_readiness: 'insufficient_do_not_conclude',
    applicable_evidence_ids: ['E-2020'],
    missing_requirements: ['temporal_scope:2025-26'],
    evidence_role_map: {
      'E-2020': {
        record_type: 'evidence',
        role: 'supporting',
        covered_dimensions: ['geographic_scope', 'target_entity', 'financial_scope'],
        partial_dimensions: [],
        mismatched_or_unestablished_dimensions: ['temporal_scope'],
      },
    },
  });
  const badge = resolveItemBadge('E-2020', 'evidence', norm);
  assert.equal(badge?.label, 'Partial / Scope-Limited');
  assert.deepEqual(badge?.mismatchedDimensions, ['temporal_scope']);
});

test('10. proposed funding without approved allocation and full adequate case distinguish cleanly', () => {
  const proposed = normalizeEvidenceCoverage({
    coverage_status: 'partial',
    conclusion_readiness: 'insufficient_do_not_conclude',
    applicable_evidence_ids: ['E-P1'],
    missing_requirements: ['financial_scope:approved_allocation'],
  });
  assert.equal(proposed.isSafeForAffirmativeConclusion, false);
  assert.equal(resolveItemBadge('E-P1', 'evidence', proposed)?.label, 'Partial / Scope-Limited');

  const ready = normalizeEvidenceCoverage({
    coverage_status: 'adequate',
    retrieval_execution_status: 'completed',
    recommended_retrieval_status: 'success',
    conclusion_readiness: 'ready_for_synthesis',
    applicable_evidence_ids: ['EVD-K1'],
    applicable_chunk_ids: ['DOC-KMC-1'],
    evidence_role_map: {
      'EVD-K1': {
        record_type: 'evidence',
        role: 'supporting',
        covered_dimensions: ['topic', 'geographic_scope', 'target_entity', 'financial_scope', 'temporal_scope'],
        partial_dimensions: [],
        mismatched_or_unestablished_dimensions: [],
      },
    },
  });
  assert.equal(ready.isSafeForAffirmativeConclusion, true);
  assert.equal(ready.isQualifiedForSynthesis, false);
  assert.equal(ready.statusContractConsistent, true);
  assert.equal(resolveItemBadge('EVD-K1', 'evidence', ready)?.label, 'Supporting');
});

test('11. Repro A: unknown execution status overrides ready_for_synthesis conservatively', () => {
  const norm = normalizeEvidenceCoverage({
    coverage_status: 'adequate',
    conclusion_readiness: 'ready_for_synthesis',
    retrieval_execution_status: 'unknown_future_status',
    recommended_retrieval_status: 'success',
    applicable_chunk_ids: ['C1'],
  });
  assert.equal(norm.knownExecutionStatus, false);
  assert.equal(norm.statusContractConsistent, false);
  assert.equal(norm.conclusionReadiness, 'insufficient_do_not_conclude');
  assert.equal(norm.isSafeForAffirmativeConclusion, false);
  assert.equal(norm.isQualifiedForSynthesis, false);
  assert.equal(resolveItemBadge('C1', 'chunk', norm)?.label, 'Partial / Scope-Limited');
});

test('12. Repro B: inconsistent partial coverage + ready_for_synthesis downgrades conservatively', () => {
  const norm = normalizeEvidenceCoverage({
    coverage_status: 'partial',
    conclusion_readiness: 'ready_for_synthesis',
    retrieval_execution_status: 'completed',
    recommended_retrieval_status: 'insufficient_evidence',
    missing_requirements: ['financial_scope:approved_allocation'],
    applicable_chunk_ids: ['C1'],
  });
  assert.equal(norm.statusContractConsistent, false);
  assert.equal(norm.conclusionReadiness, 'insufficient_do_not_conclude');
  assert.equal(norm.isSafeForAffirmativeConclusion, false);
  assert.equal(resolveItemBadge('C1', 'chunk', norm)?.label, 'Partial / Scope-Limited');
});

test('13. Repro C: incomplete response missing execution/retrieval status cannot claim affirmative safety', () => {
  const norm = normalizeEvidenceCoverage({
    coverage_status: 'adequate',
    conclusion_readiness: 'ready_for_synthesis',
    applicable_chunk_ids: ['C1'],
  });
  assert.equal(norm.knownExecutionStatus, false);
  assert.equal(norm.knownRecommendedRetrievalStatus, false);
  assert.equal(norm.statusContractConsistent, false);
  assert.equal(norm.conclusionReadiness, 'insufficient_do_not_conclude');
  assert.equal(norm.isSafeForAffirmativeConclusion, false);
  assert.equal(resolveItemBadge('C1', 'chunk', norm)?.label, 'Partial / Scope-Limited');
});

test('14. qualified_for_synthesis preserved when valid, but not equated with unrestricted affirmative safety', () => {
  for (const exec of ['completed', 'degraded']) {
    const norm = normalizeEvidenceCoverage({
      coverage_status: 'adequate_with_qualifications',
      retrieval_execution_status: exec,
      recommended_retrieval_status: 'success',
      conclusion_readiness: 'qualified_for_synthesis',
      component_degraded: exec === 'degraded',
      applicable_chunk_ids: ['C1'],
    });
    assert.equal(norm.statusContractConsistent, true);
    assert.equal(norm.conclusionReadiness, 'qualified_for_synthesis');
    assert.equal(norm.isQualifiedForSynthesis, true);
    assert.equal(norm.isSafeForAffirmativeConclusion, false);
    assert.equal(resolveItemBadge('C1', 'chunk', norm)?.label, 'Partial / Scope-Limited');
  }
});

test('15. unknown recommended_retrieval_status and malformed requirement_assessments fail conservatively', () => {
  const badRec = normalizeEvidenceCoverage({
    coverage_status: 'adequate',
    retrieval_execution_status: 'completed',
    recommended_retrieval_status: 'future_status',
    conclusion_readiness: 'ready_for_synthesis',
    applicable_chunk_ids: ['C1'],
  });
  assert.equal(badRec.knownRecommendedRetrievalStatus, false);
  assert.equal(badRec.conclusionReadiness, 'insufficient_do_not_conclude');
  assert.equal(badRec.isSafeForAffirmativeConclusion, false);

  const badReq = normalizeEvidenceCoverage({
    coverage_status: 'adequate',
    retrieval_execution_status: 'completed',
    recommended_retrieval_status: 'success',
    conclusion_readiness: 'ready_for_synthesis',
    requirement_assessments: [{ dimension: 'financial_scope', status: 'missing', mandatory: true }],
    applicable_chunk_ids: ['C1'],
  });
  assert.equal(badReq.statusContractConsistent, false);
  assert.equal(badReq.conclusionReadiness, 'insufficient_do_not_conclude');
  assert.equal(badReq.isSafeForAffirmativeConclusion, false);
});

test('16. CAV-F08 unknown-page sentinel 0 and invalid pages display Page unknown cleanly', () => {
  assert.equal(isValidDocumentPage(1), true);
  assert.equal(isValidDocumentPage(4), true);
  assert.equal(formatPageLabel(4), 'Page 4');
  assert.equal(buildDocumentPageUrl('DOC-1', 4), '/documents/DOC-1?page=4');

  for (const invalidPage of [0, -1, 1.9, NaN, Infinity, null, undefined, '4']) {
    assert.equal(isValidDocumentPage(invalidPage), false);
    assert.equal(formatPageLabel(invalidPage), 'Page unknown');
    assert.equal(buildDocumentPageUrl('DOC-1', invalidPage), '/documents/DOC-1');
  }
});
