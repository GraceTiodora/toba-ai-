import MapView from "./MapView";
import "../styles/RouteInput.css";

export default function RouteMap({ data }) {
  if (!data?.route) return null;

  const routeOptions = data.routeOptions;
  const drivingBest = routeOptions?.drivingOnly?.best || null;
  const drivingRoute = drivingBest || routeOptions?.drivingOnly || data.route;
  const startCoords = data.start;
  const endCoords = data.end;
  const startLabel = data.start_name || "Lokasi awal";
  const endLabel = data.end_name || data.destination_name || "Tujuan";

  // Selected route can be either:
  // - { path, distance_km, duration_min, ... }
  // - or legacy route objects
  const routePath = drivingRoute?.geometry || drivingRoute?.path || drivingRoute?.route || null;

  const distanceKmRaw =
    drivingRoute?.distance_km ??
    (drivingRoute?.distance != null ? drivingRoute.distance / 1000 : null);

  const durationMinRaw =
    drivingRoute?.duration_min ??
    (drivingRoute?.duration != null ? drivingRoute.duration / 60 : null) ??
    routeOptions?.drivingOnly?.duration_min ??
    (routeOptions?.drivingOnly?.duration != null ? routeOptions.drivingOnly.duration / 60 : null) ??
    data?.duration_min ??
    (data?.duration != null ? data.duration / 60 : null);

  const geometry = routePath;


  // Leaflet expects [lat, lng].
  // Backend OSRM alternatives are typically [lng, lat].
  const mapGeometry =
    Array.isArray(geometry)
      ? geometry
          .filter(
            (c) =>
              Array.isArray(c) &&
              c.length === 2 &&
              typeof c[0] === "number" &&
              typeof c[1] === "number"
          )
          .map((c) => {
            const a = c[0]; // likely lng
            const b = c[1]; // likely lat
            // Danau Toba lat ~2-3, lng ~98-99 => if a > 10 => a is likely lng
            return a > 10 ? [b, a] : [a, b];
          })
      : null;

  const distanceKm = distanceKmRaw != null ? Number(distanceKmRaw).toFixed(1) : "-";
  const durationMin = durationMinRaw != null ? Number(durationMinRaw).toFixed(0) : "-";

  return (
    <div className="route-map-card animate-fade-in-up">
      <div className="route-map-endpoints" style={{ marginBottom: 12 }}>
        <div className="route-map-endpoint">
          <span className="route-map-stat-label">Titik awal</span>
          <div className="route-map-endpoint-value">
            {startLabel}
          </div>
          <div className="route-map-endpoint-coords">
            {startCoords ? `(${Number(startCoords.lat).toFixed(4)}, ${Number(startCoords.lng).toFixed(4)})` : "-"}
          </div>
        </div>
        <div className="route-map-endpoint">
          <span className="route-map-stat-label">Titik akhir</span>
          <div className="route-map-endpoint-value">
            {endLabel}
          </div>
          <div className="route-map-endpoint-coords">
            {endCoords ? `(${Number(endCoords.lat).toFixed(4)}, ${Number(endCoords.lng).toFixed(4)})` : "-"}
          </div>
        </div>
      </div>

      <div className="route-map-stats route-map-stats-2col" style={{ marginBottom: 10 }}>
        <div className="route-map-stat">
          <span className="route-map-stat-label">Jarak</span>
          <span className="route-map-stat-value">{distanceKm} km</span>
        </div>
        <div className="route-map-stat">
          <span className="route-map-stat-label">Estimasi waktu</span>
          <span className="route-map-stat-value">{durationMin === "-" ? "Tidak tersedia" : `${durationMin} menit`}</span>
        </div>
      </div>

      {mapGeometry && (
        <div className="route-map-view">
          <MapView 
            route={mapGeometry} 
            activeMode="driving" 
            startCoords={startCoords} 
            endCoords={endCoords} 
          />
        </div>
      )}
    </div>
  );
}

