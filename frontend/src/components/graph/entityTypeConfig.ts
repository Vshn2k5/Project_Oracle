import {
  MapPin,
  Waves,
  Building2,
  Wallet,
  Scale,
  Shield,
  FolderKanban,
  FileText,
  FileCode2,
  MessageSquare,
  Quote,
  Users,
  Building,
  type LucideIcon,
} from 'lucide-react';

/* ──────────────────────────────────────────────────────────────────────────────
 *  Entity type visual configuration
 *
 *  Aligned to the authoritative backend Neo4j ontology:
 *    Domain:     Zone, Risk, Infrastructure, Mitigation, Budget, Policy, Project
 *    Provenance: Document, Chunk, Claim, Evidence
 *  Plus legacy preview aliases for explicit Preview mode compatibility.
 * ────────────────────────────────────────────────────────────────────────────── */

export interface EntityTypeConfig {
  color: string;
  bgLight: string;
  bgDark: string;
  borderLight: string;
  borderDark: string;
  icon: LucideIcon;
  label: string;
}

const primaryConfigs: Record<string, EntityTypeConfig> = {
  Zone:           { color: '#0f172a', bgLight: '#f8fafc', bgDark: '#0f172a', borderLight: '#cbd5e1', borderDark: '#334155', icon: MapPin, label: 'Zone' },
  Risk:           { color: '#b91c1c', bgLight: '#fef2f2', bgDark: '#450a0a', borderLight: '#fca5a5', borderDark: '#991b1b', icon: Waves, label: 'Risk' },
  Infrastructure: { color: '#1e40af', bgLight: '#eff6ff', bgDark: '#1e3a8a', borderLight: '#93c5fd', borderDark: '#1d4ed8', icon: Building2, label: 'Infrastructure' },
  Mitigation:     { color: '#0369a1', bgLight: '#f0f9ff', bgDark: '#0c4a6e', borderLight: '#7dd3fc', borderDark: '#0284c7', icon: Shield, label: 'Mitigation' },
  Budget:         { color: '#047857', bgLight: '#ecfdf5', bgDark: '#064e3b', borderLight: '#6ee7b7', borderDark: '#059669', icon: Wallet, label: 'Budget' },
  Policy:         { color: '#4338ca', bgLight: '#eef2ff', bgDark: '#312e81', borderLight: '#a5b4fc', borderDark: '#3730a3', icon: Scale, label: 'Policy' },
  Project:        { color: '#9333ea', bgLight: '#faf5ff', bgDark: '#3b0764', borderLight: '#d8b4fe', borderDark: '#7e22ce', icon: FolderKanban, label: 'Project' },
  Document:       { color: '#2563eb', bgLight: '#f0f6ff', bgDark: '#1e3a8a', borderLight: '#bfdbfe', borderDark: '#1d4ed8', icon: FileText, label: 'Document' },
  Chunk:          { color: '#475569', bgLight: '#f1f5f9', bgDark: '#1e293b', borderLight: '#cbd5e1', borderDark: '#475569', icon: FileCode2, label: 'Chunk' },
  Claim:          { color: '#0f766e', bgLight: '#f0fdfa', bgDark: '#134e4a', borderLight: '#5eead4', borderDark: '#0d9488', icon: MessageSquare, label: 'Claim' },
  Evidence:       { color: '#b45309', bgLight: '#fffbeb', bgDark: '#451a03', borderLight: '#fcd34d', borderDark: '#d97706', icon: Quote, label: 'Evidence' },
};

const previewAliases: Record<string, EntityTypeConfig> = {
  Location:       { ...primaryConfigs.Zone, label: 'Location' },
  'Flood Hazard': { ...primaryConfigs.Risk, label: 'Flood Hazard' },
  Intervention:   { ...primaryConfigs.Mitigation, label: 'Intervention' },
  Population:     { color: '#c2410c', bgLight: '#fff7ed', bgDark: '#7c2d12', borderLight: '#fdba74', borderDark: '#ea580c', icon: Users, label: 'Population' },
  Organization:   { color: '#334155', bgLight: '#f8fafc', bgDark: '#1e293b', borderLight: '#94a3b8', borderDark: '#475569', icon: Building, label: 'Organization' },
};

const allConfigs: Record<string, EntityTypeConfig> = {
  ...primaryConfigs,
  ...previewAliases,
};

const fallback: EntityTypeConfig = {
  color: '#64748b',
  bgLight: '#f1f5f9',
  bgDark: '#334155',
  borderLight: '#cbd5e1',
  borderDark: '#64748b',
  icon: FileText,
  label: 'Unknown',
};

export function getEntityTypeConfig(type: string): EntityTypeConfig {
  return allConfigs[type] ?? { ...fallback, label: type || 'Unknown' };
}

export function getAllEntityTypeConfigs(): { type: string; config: EntityTypeConfig }[] {
  return Object.entries(primaryConfigs).map(([type, config]) => ({ type, config }));
}
