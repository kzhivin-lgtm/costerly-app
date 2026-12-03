-- Display-only rename approved by owner, 3 December 2026.
-- Apply with the next authorized release, not during local checkpointing.
-- Canonical family_code, item/offer IDs, pricing identity and issued snapshots stay unchanged.
update public.reference_material_families set family_name = 'MFC / LDSP'
where family_code = 'melamine_faced_particleboard' and family_name is distinct from 'MFC / LDSP';
