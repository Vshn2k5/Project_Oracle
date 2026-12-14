import type { BackendEvidenceCoverage, BackendEvidenceRoleEntry, BackendRequirementAssessment } from '../types/oracleApi';

export const KNOWN_COVERAGE_STATUSES = new Set<string>([
  'empty_query',
  'unavailable_database',
  'degraded_no_candidates',
  'no_relevant_candidates',
  'conflicting_evidence',
  'uncertain_applicability',
  'adequate_with_qualifications',
  'adequate',
  'partial',
  'scope_mismatch',
  'insufficient',
]);

export const KNOWN_EXECUTION_STATUSES = new Set<string>([
  'completed',
  'degraded',
  'failed',
  'rejected_empty',
]);

export const KNOWN_CONCLUSION_READINESS = new Set<string>([
  'ready_for_synthesis',
  'qualified_for_synthesis',
  'conflict_unresolved_do_not_conclude',
  'service_degraded_do_not_conclude',
  'insufficient_do_not_conclude',
]);

export const KNOWN_RETRIEVAL_STATUSES = new Set<string>([
  'success',
  'insufficient_evidence',
  'no_relevant_context',
  'retrieval_component_unavailable',
  'database_unavailable',
]);

export interface NormalizedEvidenceCoverage {
  available: boolean;
  emptyObject: boolean;
  contractVersion: string;
  coverageStatus: string;
  knownCoverageStatus: boolean;
  recommendedRetrievalStatus: string;
  knownRecommendedRetrievalStatus: boolean;
  retrievalExecutionStatus: string;
  knownExecutionStatus: boolean;
  conclusionReadiness: string;
  knownConclusionReadiness: boolean;
  globalApplicabilitySemantics: string;
  evidenceBasis: string;
  applicabilitySummary: string;
  requirementAssessments: BackendRequirementAssessment[];
  applicableEvidenceIds: string[];
  applicableChunkIds: string[];
  backgroundEvidenceIds: string[];
  backgroundChunkIds: string[];
  evidenceRoleMap: Record<string, BackendEvidenceRoleEntry>;
  missingRequirements: string[];
  diagnosticReasons: string[];
  epistemicLimitations: string[];
  potentialConflictDetected: boolean;
  ambiguityPreserved: boolean;
  componentDegraded: boolean;
  hasConflict: boolean;
  hasServiceDegradation: boolean;
  statusContractConsistent: boolean;
  isQualifiedForSynthesis: boolean;
  isSafeForAffirmativeConclusion: boolean;
}

export interface ItemBadgeDecision {
  label: 'Supporting' | 'Partial / Scope-Limited' | 'Background Only';
  tone: 'emerald' | 'amber' | 'slate';
  coveredDimensions: string[];
  partialDimensions: string[];
  mismatchedDimensions: string[];
}

export function isValidDocumentPage(page: unknown): page is number {
  return typeof page === 'number' && Number.isInteger(page) && page >= 1;
}

export function formatPageLabel(page: unknown): string {
  return isValidDocumentPage(page) ? `Page ${page}` : 'Page unknown';
}

export function buildDocumentPageUrl(documentId: string, page: unknown): string {
  const base = `/documents/${encodeURIComponent(documentId || '')}`;
  return isValidDocumentPage(page) ? `${base}?page=${page}` : base;
}

function asStringArray(value: unknown): string[] {
  if (!Array.isArray(value)) return [];
  return value.filter((item): item is string => typeof item === 'string' && item.length > 0);
}

function asRoleEntry(value: unknown): BackendEvidenceRoleEntry | null {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return null;
  const obj = value as Record<string, unknown>;
  const role = obj.role === 'supporting' || obj.role === 'background_only' ? obj.role : null;
  if (!role) return null;
  const recordType = obj.record_type === 'chunk' ? 'chunk' : 'evidence';
  return {
    record_type: recordType,
    role,
    covered_dimensions: asStringArray(obj.covered_dimensions),
    partial_dimensions: asStringArray(obj.partial_dimensions),
    mismatched_or_unestablished_dimensions: asStringArray(obj.mismatched_or_unestablished_dimensions),
  };
}

export function normalizeEvidenceCoverage(raw: unknown): NormalizedEvidenceCoverage {
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) {
    return {
      available: false,
      emptyObject: false,
      contractVersion: 'unavailable',
      coverageStatus: 'unavailable',
      knownCoverageStatus: false,
      recommendedRetrievalStatus: 'insufficient_evidence',
      knownRecommendedRetrievalStatus: false,
      retrievalExecutionStatus: 'unknown',
      knownExecutionStatus: false,
      conclusionReadiness: 'insufficient_do_not_conclude',
      knownConclusionReadiness: false,
      globalApplicabilitySemantics:
        'union_of_records_supporting_at_least_one_requirement_verify_requirement_assessments',
      evidenceBasis: 'none',
      applicabilitySummary:
        'Applicability metadata unavailable; inspect source provenance and warnings before drawing conclusions.',
      requirementAssessments: [],
      applicableEvidenceIds: [],
      applicableChunkIds: [],
      backgroundEvidenceIds: [],
      backgroundChunkIds: [],
      evidenceRoleMap: {},
      missingRequirements: [],
      diagnosticReasons: [],
      epistemicLimitations: [],
      potentialConflictDetected: false,
      ambiguityPreserved: false,
      componentDegraded: false,
      hasConflict: false,
      hasServiceDegradation: false,
      statusContractConsistent: true,
      isQualifiedForSynthesis: false,
      isSafeForAffirmativeConclusion: false,
    };
  }

  const rec = raw as Record<string, unknown> & Partial<BackendEvidenceCoverage>;
  const keys = Object.keys(rec);
  const emptyObject = keys.length === 0;

  const rawCovStatus = typeof rec.coverage_status === 'string' ? rec.coverage_status.trim() : '';
  const knownCov = KNOWN_COVERAGE_STATUSES.has(rawCovStatus);
  const coverageStatus = rawCovStatus || 'unavailable';

  const rawExecStatus =
    typeof rec.retrieval_execution_status === 'string' ? rec.retrieval_execution_status.trim() : '';
  const knownExec = KNOWN_EXECUTION_STATUSES.has(rawExecStatus);
  const retrievalExecutionStatus = rawExecStatus ? (knownExec ? rawExecStatus : `unsupported:${rawExecStatus}`) : 'missing';

  const rawRecStatus =
    typeof rec.recommended_retrieval_status === 'string' ? rec.recommended_retrieval_status.trim() : '';
  const knownRec = KNOWN_RETRIEVAL_STATUSES.has(rawRecStatus);
  const recommendedRetrievalStatus = rawRecStatus || 'missing';

  const rawReadiness =
    typeof rec.conclusion_readiness === 'string' ? rec.conclusion_readiness.trim() : '';
  const knownReadiness = KNOWN_CONCLUSION_READINESS.has(rawReadiness);

  const potentialConflictDetected = rec.potential_conflict_detected === true;
  const ambiguityPreserved = rec.ambiguity_preserved === true;
  const componentDegraded = rec.component_degraded === true;

  const missingRequirements = asStringArray(rec.missing_requirements);

  let assessmentsMalformed = false;
  const assessments: BackendRequirementAssessment[] = [];
  if (rec.requirement_assessments !== undefined) {
    if (!Array.isArray(rec.requirement_assessments)) {
      assessmentsMalformed = true;
    } else {
      for (const rawItem of rec.requirement_assessments as unknown[]) {
        const itemObj =
          rawItem && typeof rawItem === 'object' && !Array.isArray(rawItem)
            ? (rawItem as Record<string, unknown>)
            : null;
        if (!itemObj || typeof itemObj.dimension !== 'string' || typeof itemObj.status !== 'string') {
          assessmentsMalformed = true;
        } else {
          assessments.push(rawItem as BackendRequirementAssessment);
        }
      }
    }
  }

  const anyMandatoryUnmet = assessments.some(
    (a) => a.mandatory !== false && a.status !== 'covered' && a.status !== 'broader_applicable'
  );

  const hasConflict =
    potentialConflictDetected ||
    coverageStatus === 'conflicting_evidence' ||
    rawReadiness === 'conflict_unresolved_do_not_conclude';

  const hasServiceDegradation =
    componentDegraded ||
    coverageStatus === 'unavailable_database' ||
    coverageStatus === 'degraded_no_candidates' ||
    rawExecStatus === 'failed' ||
    rawExecStatus === 'degraded' ||
    rawReadiness === 'service_degraded_do_not_conclude';

  const completeAndCompatibleBase =
    !emptyObject &&
    knownCov &&
    knownExec &&
    knownRec &&
    knownReadiness &&
    !hasConflict &&
    !ambiguityPreserved &&
    missingRequirements.length === 0 &&
    !assessmentsMalformed &&
    !anyMandatoryUnmet;

  const isValidReady =
    completeAndCompatibleBase &&
    !hasServiceDegradation &&
    coverageStatus === 'adequate' &&
    rawReadiness === 'ready_for_synthesis' &&
    rawExecStatus === 'completed' &&
    rawRecStatus === 'success';

  const isValidQualified =
    completeAndCompatibleBase &&
    coverageStatus === 'adequate_with_qualifications' &&
    rawReadiness === 'qualified_for_synthesis' &&
    (rawExecStatus === 'completed' || rawExecStatus === 'degraded') &&
    rawRecStatus === 'success';

  let conclusionReadiness = 'insufficient_do_not_conclude';
  let statusContractConsistent = true;
  if (hasConflict) {
    conclusionReadiness = 'conflict_unresolved_do_not_conclude';
    if (rawReadiness === 'ready_for_synthesis' || rawReadiness === 'qualified_for_synthesis') {
      statusContractConsistent = false;
    }
  } else if (isValidReady) {
    conclusionReadiness = 'ready_for_synthesis';
  } else if (isValidQualified) {
    conclusionReadiness = 'qualified_for_synthesis';
  } else if (hasServiceDegradation) {
    conclusionReadiness = 'service_degraded_do_not_conclude';
    if (rawReadiness === 'ready_for_synthesis' || rawReadiness === 'qualified_for_synthesis') {
      statusContractConsistent = false;
    }
  } else {
    conclusionReadiness = 'insufficient_do_not_conclude';
    if (
      rawReadiness === 'ready_for_synthesis' ||
      rawReadiness === 'qualified_for_synthesis' ||
      Boolean(rawExecStatus && !knownExec) ||
      Boolean(rawRecStatus && !knownRec) ||
      Boolean(rawCovStatus && !knownCov) ||
      assessmentsMalformed
    ) {
      statusContractConsistent = false;
    }
  }

  const roleMap: Record<string, BackendEvidenceRoleEntry> = {};
  if (rec.evidence_role_map && typeof rec.evidence_role_map === 'object' && !Array.isArray(rec.evidence_role_map)) {
    for (const [k, v] of Object.entries(rec.evidence_role_map)) {
      const parsed = asRoleEntry(v);
      if (parsed) roleMap[k] = parsed;
    }
  }

  const available = !emptyObject && (knownCov || Boolean(rawCovStatus) || Boolean(rec.applicability_summary));
  const summary =
    typeof rec.applicability_summary === 'string' && rec.applicability_summary.trim()
      ? rec.applicability_summary
      : !statusContractConsistent
        ? 'Applicability metadata is incomplete or internally inconsistent; withholding synthesis readiness conservatively.'
        : 'Coverage details incomplete; inspect missing requirements and provenance carefully.';

  return {
    available,
    emptyObject,
    contractVersion: typeof rec.contract_version === 'string' && rec.contract_version ? rec.contract_version : 'unknown',
    coverageStatus: knownCov ? coverageStatus : rawCovStatus ? `unsupported:${rawCovStatus}` : 'unavailable',
    knownCoverageStatus: knownCov,
    recommendedRetrievalStatus: knownRec
      ? recommendedRetrievalStatus
      : rawRecStatus
        ? `unsupported:${rawRecStatus}`
        : 'missing',
    knownRecommendedRetrievalStatus: knownRec,
    retrievalExecutionStatus,
    knownExecutionStatus: knownExec,
    conclusionReadiness,
    knownConclusionReadiness: knownReadiness,
    globalApplicabilitySemantics:
      typeof rec.global_applicability_semantics === 'string' && rec.global_applicability_semantics
        ? rec.global_applicability_semantics
        : 'union_of_records_supporting_at_least_one_requirement_verify_requirement_assessments',
    evidenceBasis: typeof rec.evidence_basis === 'string' && rec.evidence_basis ? rec.evidence_basis : 'none',
    applicabilitySummary: summary,
    requirementAssessments: assessments,
    applicableEvidenceIds: asStringArray(rec.applicable_evidence_ids),
    applicableChunkIds: asStringArray(rec.applicable_chunk_ids),
    backgroundEvidenceIds: asStringArray(rec.background_evidence_ids),
    backgroundChunkIds: asStringArray(rec.background_chunk_ids),
    evidenceRoleMap: roleMap,
    missingRequirements,
    diagnosticReasons: asStringArray(rec.diagnostic_reasons),
    epistemicLimitations: asStringArray(rec.epistemic_limitations),
    potentialConflictDetected,
    ambiguityPreserved,
    componentDegraded,
    hasConflict,
    hasServiceDegradation,
    statusContractConsistent,
    isQualifiedForSynthesis: isValidQualified,
    isSafeForAffirmativeConclusion: isValidReady,
  };
}

export function resolveItemBadge(
  itemId: string,
  itemType: 'evidence' | 'chunk',
  normalized: NormalizedEvidenceCoverage
): ItemBadgeDecision | null {
  if (!normalized.available) {
    return {
      label: 'Background Only',
      tone: 'slate',
      coveredDimensions: [],
      partialDimensions: [],
      mismatchedDimensions: [],
    };
  }

  const roleEntry = normalized.evidenceRoleMap[itemId];
  const inApp =
    itemType === 'evidence'
      ? normalized.applicableEvidenceIds.includes(itemId)
      : normalized.applicableChunkIds.includes(itemId);
  const inBg =
    itemType === 'evidence'
      ? normalized.backgroundEvidenceIds.includes(itemId)
      : normalized.backgroundChunkIds.includes(itemId);

  if (roleEntry?.role === 'background_only' || (!inApp && inBg)) {
    return {
      label: 'Background Only',
      tone: 'slate',
      coveredDimensions: roleEntry?.covered_dimensions ?? [],
      partialDimensions: roleEntry?.partial_dimensions ?? [],
      mismatchedDimensions: roleEntry?.mismatched_or_unestablished_dimensions ?? [],
    };
  }

  if (roleEntry?.role === 'supporting' || inApp) {
    const coveredDims = roleEntry?.covered_dimensions ?? [];
    const partialDims = roleEntry?.partial_dimensions ?? [];
    const mismatchedDims = roleEntry?.mismatched_or_unestablished_dimensions ?? [];
    const fullReady =
      normalized.isSafeForAffirmativeConclusion &&
      normalized.conclusionReadiness === 'ready_for_synthesis' &&
      partialDims.length === 0 &&
      mismatchedDims.length === 0;

    if (fullReady) {
      return {
        label: 'Supporting',
        tone: 'emerald',
        coveredDimensions: coveredDims,
        partialDimensions: partialDims,
        mismatchedDimensions: mismatchedDims,
      };
    }

    return {
      label: 'Partial / Scope-Limited',
      tone: 'amber',
      coveredDimensions: coveredDims,
      partialDimensions: partialDims,
      mismatchedDimensions: mismatchedDims,
    };
  }

  return null;
}
