import type { DocumentPageContent } from '../../types/documents';

export const mockDocumentContent: Record<string, DocumentPageContent[]> = {
  'DOC-001': [
    {
      page: 1,
      extractionMethod: 'pdf_text',
      contentType: 'Executive Summary & Introduction',
      text: `GOVERNMENT OF KERALA — DISASTER MANAGEMENT AUTHORITY
DISTRICT DISASTER MANAGEMENT PLAN (DDMP) 2024 — ERNAKULAM DISTRICT

1.0 EXECUTIVE SUMMARY
Ernakulam District is characteristically prone to hydro-meteorological hazards owing to its unique topographical configuration, being bisected by two major perennial rivers—the Periyar and the Muvattupuzha. Rapid urbanization across the Greater Cochin region has compounded natural flood risks through wetland reclamation, narrowing of natural floodways, and progressive siltation of arterial drainage canals.

2.0 FLOOD HAZARD ZONATION
The District Disaster Management Authority (DDMA) has demarcated 3 primary flood vulnerability zones:
- Tier-1 (Critical Lowlands): Aluva, Paravur, and Kalamassery Municipalities. Inundation depth exceeds 2.5m during peak river discharge exceeding 3,200 m³/s.
- Tier-2 (Moderate Inundation): Edappally, Tripunithura, and Thrikkakara.
- Tier-3 (Tidal Surge & Coastal): Vypin and Chellanam coastal segments experiencing concurrent high-tide and riverine outflow backpressure.`,
      chunks: [
        {
          id: 'chunk-doc-001-01',
          page: 1,
          chunkIndex: 1,
          tokenCount: 142,
          content: 'Ernakulam District is characteristically prone to hydro-meteorological hazards owing to its unique topographical configuration, being bisected by two major perennial rivers—the Periyar and the Muvattupuzha. Rapid urbanization across the Greater Cochin region has compounded natural flood risks.',
          extractedEntities: ['Ernakulam District', 'Periyar River', 'Muvattupuzha River', 'Greater Cochin Region'],
          relevanceScore: 0.96,
        },
        {
          id: 'chunk-doc-001-02',
          page: 1,
          chunkIndex: 2,
          tokenCount: 168,
          content: 'The District Disaster Management Authority has demarcated 3 primary flood vulnerability zones. Tier-1 Critical Lowlands encompasses Aluva, Paravur, and Kalamassery Municipalities where inundation depth exceeds 2.5m during peak river discharge exceeding 3,200 m³/s.',
          extractedEntities: ['DDMA', 'Aluva Municipality', 'Paravur Municipality', 'Kalamassery', 'Tier-1 Flood Zone'],
          relevanceScore: 0.98,
        },
      ],
    },
    {
      page: 43,
      extractionMethod: 'pdf_text',
      contentType: 'Hydraulic Capacity & Evacuation Routes',
      text: `SECTION 4.3: CRITICAL EVACUATION PROTOCOLS & RELIEF SHELTERS

4.3.1 Primary Road Corridors & Submergence Thresholds
The National Highway 544 bridge approaches at Aluva remain vulnerable to submersion when Periyar river gauge reaches 6.2m MSL. Emergency vehicular diversion must be routed through Seaport-Airport Road and Kundannoor bypass within 90 minutes of yellow alert escalation.

4.3.2 Identified Multipurpose Relief Shelters:
1. Aluva UC College Auditorium (Capacity: 1,800 persons; equipped with solar back-up and emergency RO plant).
2. Government Higher Secondary School, Kalamassery (Capacity: 1,200 persons).
3. North Paravur Town Hall (Capacity: 950 persons).`,
      chunks: [
        {
          id: 'chunk-doc-001-03',
          page: 43,
          chunkIndex: 3,
          tokenCount: 155,
          content: 'The National Highway 544 bridge approaches at Aluva remain vulnerable to submersion when Periyar river gauge reaches 6.2m MSL. Emergency vehicular diversion must be routed through Seaport-Airport Road within 90 minutes.',
          extractedEntities: ['NH 544 Aluva Bridge', 'Periyar River Gauge', 'Seaport-Airport Road', 'Aluva UC College'],
          relevanceScore: 0.94,
        },
      ],
    },
  ],
  'DOC-002': [
    {
      page: 1,
      extractionMethod: 'ocr',
      contentType: 'Spatial Zonation & Inundation Contours',
      text: `KERALA STATE DISASTER MANAGEMENT AUTHORITY (KSDMA)
SPATIAL FLOOD HAZARD ATLAS — 1:25,000 SCALE

METHODOLOGY AND HYDROLOGIC MAPPING:
Hydraulic simulations were conducted using 2D hydrodynamic HEC-RAS coupled with 10m Cartosat Digital Elevation Models (DEM). 

RISK CLASSIFICATION MATRIX:
- Return Period 1-in-25 Years: 18.4% of urban land area in Ernakulam district falls under the >1.5m flood depth envelope.
- Return Period 1-in-100 Years: Inundation spreads to 31.2% of built-up urban space, impacting over 420 critical infrastructure assets including 14 primary sub-stations and 6 hospitals.`,
      chunks: [
        {
          id: 'chunk-doc-002-01',
          page: 1,
          chunkIndex: 1,
          tokenCount: 138,
          content: 'Hydraulic simulations were conducted using 2D hydrodynamic HEC-RAS coupled with 10m Cartosat DEM. In 1-in-25 year return period events, 18.4% of urban land area in Ernakulam falls under >1.5m depth envelope.',
          extractedEntities: ['KSDMA', 'HEC-RAS Model', 'Cartosat DEM', '1-in-25 Year Flood'],
          relevanceScore: 0.97,
        },
      ],
    },
  ],
  'DOC-003': [
    {
      page: 1,
      extractionMethod: 'pdf_text',
      contentType: 'Drainage Canal Audit',
      text: `KERALA WATER AUTHORITY & KOCHI MUNICIPAL CORPORATION
URBAN DRAINAGE AUDIT & SILTATION ASSESSMENT 2024

MAJOR CANAL DISCHARGE CAPACITY SURVEY:
1. Mullassery Canal: Current silt accumulation 68%; effective discharge reduced to 12.4 m³/s against design capacity of 38.0 m³/s.
2. Thevara-Perandoor Canal: 14 severe bottlenecks identified near railway cross-culverts; silt depth ranges from 1.2m to 2.4m.
3. Edappally Canal: Tidal lock occurs at both north and south sluice gates during astronomical high tide (+1.42m CD).

RECOMMENDATIONS:
Immediate deployment of robotic amphibious excavators for Mullassery Canal desilting before the onset of South-West Monsoon.`,
      chunks: [
        {
          id: 'chunk-doc-003-01',
          page: 1,
          chunkIndex: 1,
          tokenCount: 160,
          content: 'Mullassery Canal current silt accumulation is 68%, reducing discharge to 12.4 m³/s against design 38.0 m³/s. Thevara-Perandoor Canal has 14 severe bottlenecks near railway cross-culverts.',
          extractedEntities: ['Mullassery Canal', 'Thevara-Perandoor Canal', 'Edappally Canal', 'KWA', 'Robotic Excavators'],
          relevanceScore: 0.95,
        },
      ],
    },
  ],
};
