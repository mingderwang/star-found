-- star-found initial schema: telescopes, exposures, sources, detections,
-- transients, sn_candidates, moving_objects, morphology_flags, archival_matches.
-- Requires: pgcrypto (gen_random_uuid), postgis.

CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE telescopes (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name TEXT NOT NULL UNIQUE,
  latitude_deg DOUBLE PRECISION,
  longitude_deg DOUBLE PRECISION,
  aperture_m DOUBLE PRECISION,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE exposures (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  telescope_id UUID NOT NULL REFERENCES telescopes(id) ON DELETE CASCADE,
  field_name TEXT,
  pointing GEOGRAPHY(Point, 4326) NOT NULL,
  ra_deg DOUBLE PRECISION NOT NULL,
  dec_deg DOUBLE PRECISION NOT NULL,
  mjd DOUBLE PRECISION NOT NULL,
  band TEXT NOT NULL,
  exptime_s DOUBLE PRECISION,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX exposures_pointing_gix ON exposures USING GIST (pointing);
CREATE INDEX exposures_mjd_idx ON exposures (mjd);

CREATE TABLE sources (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name TEXT NOT NULL,
  pos GEOGRAPHY(Point, 4326) NOT NULL,
  ra_deg DOUBLE PRECISION NOT NULL,
  dec_deg DOUBLE PRECISION NOT NULL,
  mag_mean DOUBLE PRECISION,
  band TEXT,
  source_type TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX sources_pos_gix ON sources USING GIST (pos);

CREATE TABLE detections (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  source_id UUID REFERENCES sources(id) ON DELETE SET NULL,
  exposure_id UUID NOT NULL REFERENCES exposures(id) ON DELETE CASCADE,
  pos GEOGRAPHY(Point, 4326) NOT NULL,
  ra_deg DOUBLE PRECISION NOT NULL,
  dec_deg DOUBLE PRECISION NOT NULL,
  mag DOUBLE PRECISION NOT NULL,
  mag_err DOUBLE PRECISION,
  band TEXT NOT NULL,
  snr DOUBLE PRECISION,
  mjd DOUBLE PRECISION NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX detections_pos_gix ON detections USING GIST (pos);
CREATE INDEX detections_exposure_idx ON detections (exposure_id);
CREATE INDEX detections_mjd_idx ON detections (mjd);

CREATE TABLE transients (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  detection_id UUID NOT NULL REFERENCES detections(id) ON DELETE CASCADE,
  source_id UUID REFERENCES sources(id) ON DELETE SET NULL,
  pos GEOGRAPHY(Point, 4326) NOT NULL,
  ra_deg DOUBLE PRECISION NOT NULL,
  dec_deg DOUBLE PRECISION NOT NULL,
  discovery_mag DOUBLE PRECISION NOT NULL,
  band TEXT NOT NULL,
  score DOUBLE PRECISION NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT 'new' CHECK (status IN ('new','confirmed','rejected','archived')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX transients_pos_gix ON transients USING GIST (pos);
CREATE INDEX transients_status_idx ON transients (status);

CREATE TABLE sn_candidates (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  transient_id UUID NOT NULL REFERENCES transients(id) ON DELETE CASCADE,
  score DOUBLE PRECISION NOT NULL DEFAULT 0,
  sn_type TEXT NOT NULL DEFAULT 'unknown',
  redshift DOUBLE PRECISION,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX sn_candidates_transient_idx ON sn_candidates (transient_id);

CREATE TABLE moving_objects (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  transient_id UUID REFERENCES transients(id) ON DELETE SET NULL,
  arcsec_per_hour DOUBLE PRECISION NOT NULL,
  direction_deg DOUBLE PRECISION,
  mpc_designation TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE morphology_flags (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  detection_id UUID NOT NULL REFERENCES detections(id) ON DELETE CASCADE,
  kind TEXT NOT NULL,
  score DOUBLE PRECISION NOT NULL DEFAULT 0,
  detail TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX morphology_flags_detection_idx ON morphology_flags (detection_id);

CREATE TABLE archival_matches (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  transient_id UUID NOT NULL REFERENCES transients(id) ON DELETE CASCADE,
  catalog TEXT NOT NULL,
  catalog_id TEXT NOT NULL,
  separation_arcsec DOUBLE PRECISION NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX archival_matches_transient_idx ON archival_matches (transient_id);
