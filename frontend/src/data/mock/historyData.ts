import type {
  AnalysisItemSummary,
  AnalysisRecordDetail,
  AnalysisSummaryStats,
} from '../../types/history';

/* ──────────────────────────────────────────────────────────────────────────────
 *  Mock Data for Analysis History & Detail Records
 * ────────────────────────────────────────────────────────────────────────────── */

export const mockHistorySummaries: AnalysisItemSummary[] = [
  {
    id: 'ANL-2026-089',
    displayId: '#ORA-006',
    question: 'Which areas in Ernakulam should be prioritized for flood mitigation and drainage infrastructure retrofitting?',
    category: 'Flood Risk',
    timestamp: '2026-09-24 10:42 AM',
    status: 'verified',
    evidenceCount: 14,
    verifiedByCount: 5,
    summaryText: 'Recommends prioritizing West Kochi (Mattancherry/Fort Kochi) and Perandoor Canal bottleneck retrofitting based on elevation profiles and historical 2018/2024 inundation records.',
  },
  {
    id: 'ANL-2026-088',
    displayId: '#ORA-005',
    question: 'How should disaster management funds ($12.5M) be allocated across coastal embankments and urban pumping stations?',
    category: 'Budget & Finance',
    timestamp: '2026-09-21 03:15 PM',
    status: 'verified',
    evidenceCount: 11,
    verifiedByCount: 5,
    summaryText: 'Recommends 60% ($7.5M) allocation to high-capacity storm water pumps at Kaloor/Edappally and 40% ($5M) for tidal sluice gate automation along the Vembanad estuary.',
  },
  {
    id: 'ANL-2026-087',
    displayId: '#ORA-004',
    question: 'What policy constraints and CRZ regulations apply to constructing emergency flood walls along the Periyar River banks near Aluva?',
    category: 'Policy & Compliance',
    timestamp: '2026-09-18 11:30 AM',
    status: 'partially_verified',
    evidenceCount: 9,
    verifiedByCount: 4,
    summaryText: 'Identifies CRZ-III 200m buffer restriction exceptions under State Disaster Management Act Section 39 for non-permanent geotextile embankments.',
  },
  {
    id: 'ANL-2026-086',
    displayId: '#ORA-003',
    question: 'Evaluation of evacuation route resiliency and shelter capacity in low-lying panchayats during severe monsoon surges.',
    category: 'Mitigation & Preparedness',
    timestamp: '2026-09-14 09:10 AM',
    status: 'verified',
    evidenceCount: 16,
    verifiedByCount: 5,
    summaryText: 'Designates 18 primary relief centers in Kalamassery and Paravur with emergency power backups and mobile flood barrier deployment teams.',
  },
  {
    id: 'ANL-2026-085',
    displayId: '#ORA-002',
    question: 'Structural integrity assessment of century-old drainage culverts along the MG Road commercial corridor.',
    category: 'Infrastructure',
    timestamp: '2026-09-10 04:45 PM',
    status: 'conflicting',
    evidenceCount: 8,
    verifiedByCount: 3,
    summaryText: 'Conflicting historical maintenance logs vs recent drone thermal inspection data regarding reinforcement corrosion levels in Culvert #4.',
  },
  {
    id: 'ANL-2026-084',
    displayId: '#ORA-001',
    question: 'Feasibility analysis of green-infrastructure retention basins in Kakkanad IT zone to mitigate peak discharge.',
    category: 'Infrastructure',
    timestamp: '2026-09-05 02:20 PM',
    status: 'insufficient',
    evidenceCount: 4,
    verifiedByCount: 2,
    summaryText: 'Insufficient soil percolation testing data provided in existing municipal surveys to confirm subsurface absorption capacity.',
  },
];

export const mockHistoryStats: AnalysisSummaryStats = {
  total: 48,
  verified: 34,
  partiallyVerified: 8,
  needsReview: 4,
  failed: 2,
};

export const mockAnalysisDetails: Record<string, AnalysisRecordDetail> = {
  'ANL-2026-089': {
    id: 'ANL-2026-089',
    displayId: '#ORA-006',
    question: 'Which areas in Ernakulam should be prioritized for flood mitigation and drainage infrastructure retrofitting?',
    category: 'Flood Risk',
    timestamp: '2026-09-24 10:42 AM',
    status: 'verified',
    evidenceCount: 14,
    recommendation: {
      title: 'Prioritize West Kochi & Perandoor Canal Desiltation',
      text: 'Oracle recommends considering a two-phase intervention strategy: Phase 1 should focus on emergency desiltation and widening of the Perandoor Canal bottleneck near Elamakkara (Chainage 4+200), combined with automated tidal gates in West Kochi (Mattancherry & Fort Kochi). Phase 2 should expand retention capacity along the Kaloor-Kadavanthra drain line.',
      supportingFactors: [
        'Perandoor Canal currently operates at only 38% hydraulic discharge capacity due to heavy siltation.',
        'West Kochi experiences recurring tidal inundation compounded by high monsoon run-off during spring tides.',
        'High density of critical civic assets (hospitals, power substations) within the 1.5m flood risk zone.',
      ],
      constraints: [
        'Encroachment along canal banks restricts heavy excavator machinery access at Chainage 5+100.',
        'Coastal Regulation Zone (CRZ-II) clearance required for estuary-facing gate structures.',
      ],
      alternativesConsidered: [
        'Complete reconstruction of the canal wall (rejected due to 24-month construction timeline and $18M cost).',
        'Relocation of low-lying power substations (rejected due to urban land scarcity and grid disruption).',
      ],
      limitations: [
        'Hydraulic discharge modeling relies on 2024 rainfall intensity data; cloudburst events exceeding 120mm/hr may exceed design thresholds.',
      ],
    },
    decisionSynthesis: {
      summary: 'Synthesis integrates independent analysis from 5 specialist agents: Risk Analysis identified critical inundation zones; Infrastructure evaluated discharge bottlenecks; Budget verified $12.5M capital feasibility; Policy confirmed environmental compliance; Mitigation established emergency response readiness.',
      agentContributions: [
        {
          agentName: 'Risk Analysis Agent',
          role: 'Hydrological & Inundation Risk Modeling',
          keyInsight: 'Identified 4.2 km² of high-vulnerability urban zone in West Kochi susceptible to 1.8m inundation during 25-year flood events.',
        },
        {
          agentName: 'Infrastructure Planning Agent',
          role: 'Drainage & Asset Structural Integrity',
          keyInsight: 'Highlighted 3 critical hydraulic bottlenecks: Perandoor Canal railway culvert, MG Road drain junction, and Muttar river confluence.',
        },
        {
          agentName: 'Budget Prioritization Agent',
          role: 'Capital Allocation & Cost Efficiency',
          keyInsight: 'Confirmed $7.5M immediate phase allocation delivers highest ROI in flood damage prevention per dollar spent.',
        },
        {
          agentName: 'Policy & Compliance Agent',
          role: 'Regulatory & CRZ Framework Verification',
          keyInsight: 'Verified compliance under SDMA emergency powers (Section 39) allowing fast-tracked tender process.',
        },
        {
          agentName: 'Mitigation & Preparedness Agent',
          role: 'Civic Response & Emergency Logistics',
          keyInsight: 'Mapped 14 safe evacuation corridors and designated 6 primary emergency shelter hubs with backup generators.',
        },
      ],
    },
    agentFindings: [
      {
        agentId: 'AGENT-RISK-01',
        agentName: 'Risk Analysis Agent',
        role: 'Hydrological & Inundation Risk Modeling',
        summaryFinding: 'High-resolution hydrodynamic modeling indicates that rainfall exceeding 80mm in 6 hours leads to severe waterlogging in West Kochi and central canal corridors.',
        keyFactors: [
          'High water table combined with low elevation (0.5m - 1.2m above MSL).',
          'Coincidence of spring tide (>1.4m CD) and heavy upstream discharge from Periyar river.',
        ],
        constraints: [
          'Lack of real-time sensor coverage in minor secondary storm drains.',
        ],
        evidenceCount: 4,
        sourceDocuments: [
          { id: 'DOC-001', title: 'Ernakulam District Disaster Management Plan (DDMP 2024)', pages: [14, 28, 42] },
          { id: 'DOC-003', title: 'Kochi Smart City Drainage Master Plan', pages: [19, 55] },
        ],
      },
      {
        agentId: 'AGENT-INFRA-02',
        agentName: 'Infrastructure Planning Agent',
        role: 'Drainage & Asset Structural Integrity',
        summaryFinding: 'Perandoor and Changadampuzha canals are severely bottlenecked by narrow culverts, illegal utility pipeline crossings, and heavy siltation.',
        keyFactors: [
          'Railway culvert at Elamakkara restricts flow cross-section by 45%.',
          'Sediment depth averages 1.2 meters along 3.8 km of canal bed.',
        ],
        constraints: [
          'High-voltage underground cable crossing near Kaloor prevents deep dredging without KSEB coordination.',
        ],
        evidenceCount: 3,
        sourceDocuments: [
          { id: 'DOC-002', title: 'State Water Resources Department Audit Report', pages: [31, 33] },
        ],
      },
      {
        agentId: 'AGENT-BUDGET-03',
        agentName: 'Budget Prioritization Agent',
        role: 'Capital Allocation & Cost Efficiency',
        summaryFinding: 'Allocating $7.5M to Perandoor desiltation and automated sluice gates yields a estimated $42M in avoided flood damages to commercial and residential structures.',
        keyFactors: [
          'High benefit-cost ratio (B/C = 5.6) for desiltation versus new canal construction.',
          'NDRF disaster mitigation fund matching grant available until Q4 2026.',
        ],
        constraints: [
          'Fund disbursement requires quarterly milestone audit approval by State Finance Ministry.',
        ],
        evidenceCount: 2,
        sourceDocuments: [
          { id: 'DOC-004', title: 'Kerala State Disaster Mitigation Fund Guidelines 2025', pages: [8, 12] },
        ],
      },
      {
        agentId: 'AGENT-POLICY-04',
        agentName: 'Policy & Compliance Agent',
        role: 'Regulatory & CRZ Framework Verification',
        summaryFinding: 'Emergency desiltation and gate maintenance are exempt from lengthy EIA requirements under CRZ Notification 2019 paragraph 4(ii).',
        keyFactors: [
          'Maintenance of existing water bodies is a permissible activity in CRZ-II and CRZ-III zones.',
          'Public notification required 15 days prior to work commencement.',
        ],
        constraints: [
          'No permanent concrete structures allowed within 50m of tidal water line without KCZMA permit.',
        ],
        evidenceCount: 3,
        sourceDocuments: [
          { id: 'DOC-005', title: 'Coastal Regulation Zone (CRZ) Notification & Local Governance Guidelines', pages: [22, 27] },
        ],
      },
      {
        agentId: 'AGENT-MITIG-05',
        agentName: 'Mitigation & Preparedness Agent',
        role: 'Civic Response & Emergency Logistics',
        summaryFinding: 'Pre-positioning 8 high-capacity dewatering pumps in Kaloor and Fort Kochi ensures flood drawdown time decreases from 36 hours to under 6 hours.',
        keyFactors: [
          'Immediate protection for 45,000 residents in vulnerable ward clusters.',
          'Established clear evacuation routes with signage to Paravur shelter hubs.',
        ],
        constraints: [
          'Requires 24/7 dedicated diesel generator fuel reserves during monsoon peak.',
        ],
        evidenceCount: 2,
        sourceDocuments: [
          { id: 'DOC-001', title: 'Ernakulam District Disaster Management Plan (DDMP 2024)', pages: [88, 92] },
        ],
      },
    ],
    evidenceItems: [
      {
        id: 'EVD-101',
        documentId: 'DOC-001',
        documentTitle: 'Ernakulam District Disaster Management Plan (DDMP 2024)',
        documentType: 'Government Master Plan',
        page: 42,
        quote: 'Perandoor canal discharges storm water from 14 municipal wards. Siltation levels exceeding 1.0m reduce carrying capacity from 45 m³/s to less than 18 m³/s, triggering severe localized flooding during 100mm/day rainfall events.',
        status: 'VERIFIED',
        confidenceScore: 0.96,
      },
      {
        id: 'EVD-102',
        documentId: 'DOC-003',
        documentTitle: 'Kochi Smart City Drainage Master Plan',
        documentType: 'Engineering Assessment',
        page: 19,
        quote: 'West Kochi low-lying areas (Wards 1-5, 22-26) suffer tidal backflow inundation due to non-functional manually operated wooden sluice gates at Mattancherry outlet.',
        status: 'VERIFIED',
        confidenceScore: 0.94,
      },
      {
        id: 'EVD-103',
        documentId: 'DOC-002',
        documentTitle: 'State Water Resources Department Audit Report',
        documentType: 'Audit Report',
        page: 31,
        quote: 'Railway culvert #14 at Elamakkara maintains a bottleneck width of 3.2m compared to the upstream canal width of 7.5m, causing hydraulic backwater head loss of 0.65m.',
        status: 'VERIFIED',
        confidenceScore: 0.98,
      },
      {
        id: 'EVD-104',
        documentId: 'DOC-005',
        documentTitle: 'Coastal Regulation Zone (CRZ) Notification & Local Governance Guidelines',
        documentType: 'Policy Document',
        page: 22,
        quote: 'Desiltation and restoration of existing natural and artificial storm water channels within municipal limits shall not require prior environmental clearance provided no land reclamation occurs.',
        status: 'VERIFIED',
        confidenceScore: 0.92,
      },
    ],
    graphContext: {
      entities: [
        { id: 'ENT-001', label: 'Perandoor Canal Corridor', type: 'Location' },
        { id: 'ENT-002', label: 'Monsoon Surge Hazard', type: 'Flood Hazard' },
        { id: 'ENT-003', label: 'Elamakkara Railway Culvert', type: 'Infrastructure' },
        { id: 'ENT-004', label: 'Emergency Desiltation Grant', type: 'Budget' },
        { id: 'ENT-005', label: 'Kerala SDMA Section 39', type: 'Policy' },
        { id: 'ENT-006', label: 'Ernakulam District Collectorate', type: 'Organization' },
      ],
      relationships: [
        { id: 'REL-001', sourceId: 'ENT-002', targetId: 'ENT-001', label: 'AFFECTS' },
        { id: 'REL-002', sourceId: 'ENT-003', targetId: 'ENT-001', label: 'LOCATED_IN' },
        { id: 'REL-003', sourceId: 'ENT-004', targetId: 'ENT-001', label: 'FUNDS_INTERVENTION' },
        { id: 'REL-004', sourceId: 'ENT-005', targetId: 'ENT-004', label: 'GOVERNS' },
        { id: 'REL-005', sourceId: 'ENT-006', targetId: 'ENT-004', label: 'MANAGES' },
      ],
    },
    sourceTrace: [
      {
        id: 'TRC-1',
        level: 'recommendation',
        title: 'Oracle Final Recommendation',
        detail: 'Prioritize desiltation of Perandoor Canal & automated sluice gates in West Kochi.',
        children: [
          {
            id: 'TRC-2',
            level: 'agent',
            title: 'Infrastructure & Risk Specialist Findings',
            detail: 'Culvert #14 bottleneck and 1.2m sediment depth identified as primary hydraulic causes.',
            children: [
              {
                id: 'TRC-3',
                level: 'claim',
                title: 'Claim: Perandoor carrying capacity reduced by 62%',
                detail: 'Discharge capacity dropped from 45 m³/s to 18 m³/s.',
                children: [
                  {
                    id: 'TRC-4',
                    level: 'evidence',
                    title: 'Evidence Chunk #101 (Confidence 96%)',
                    detail: 'Siltation levels exceeding 1.0m reduce carrying capacity from 45 m³/s to 18 m³/s.',
                    documentId: 'DOC-001',
                    page: 42,
                    children: [
                      {
                        id: 'TRC-5',
                        level: 'document',
                        title: 'Ernakulam District Disaster Management Plan (DDMP 2024)',
                        detail: 'Official Government Master Plan published by Kerala SDMA.',
                        documentId: 'DOC-001',
                        page: 42,
                      },
                    ],
                  },
                ],
              },
            ],
          },
        ],
      },
    ],
    verificationStatus: {
      overallStatus: 'verified',
      summaryText: 'All 5 specialist findings are fully supported by 14 ground-truth document passages and consistent with Neo4j Knowledge Graph ontology.',
      checks: [
        { id: 'CHK-01', name: 'Evidence Document Citation', status: 'passed', detail: '14 citations mapped to verified pages in DDMP 2024 and Drainage Audit.' },
        { id: 'CHK-02', name: 'Knowledge Graph Consistency', status: 'passed', detail: 'Entities & relationships match Neo4j ontology topology with 0 conflicts.' },
        { id: 'CHK-03', name: 'Policy Constraint Check', status: 'passed', detail: 'Exempt from long EIA under CRZ Notification 2019 Sec 4(ii).' },
        { id: 'CHK-04', name: 'Source Trace Completeness', status: 'passed', detail: '100% of factual assertions traced back to source document pages.' },
      ],
    },
    pipelineStatus: {
      created: '2026-09-24 10:40:02 AM',
      retrieved: '2026-09-24 10:40:45 AM',
      analyzed: '2026-09-24 10:41:30 AM',
      verified: '2026-09-24 10:42:10 AM',
      completed: '2026-09-24 10:42:15 AM',
    },
  },
};
