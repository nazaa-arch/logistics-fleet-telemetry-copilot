import type {
  AnomalyAlert,
  AnomalySeverity,
  CopilotBriefing,
  RouteMetrics,
  ScorSummary,
  ShipmentRecord,
  TelemetryPing,
} from "./types";

const EARTH_RADIUS_KM = 6371.0088;
const IDLE_SPEED_THRESHOLD_KMH = 2.0;
const IDLE_BURN_LPH = 2.4;

export function haversineKm(lat1: number, lon1: number, lat2: number, lon2: number): number {
  const toRad = (deg: number) => (deg * Math.PI) / 180;
  const phi1 = toRad(lat1);
  const phi2 = toRad(lat2);
  const dPhi = toRad(lat2 - lat1);
  const dLambda = toRad(lon2 - lon1);
  const a =
    Math.sin(dPhi / 2) ** 2 +
    Math.cos(phi1) * Math.cos(phi2) * Math.sin(dLambda / 2) ** 2;
  const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(Math.max(0, 1 - a)));
  return EARTH_RADIUS_KM * c;
}

function isOnTime(shp: ShipmentRecord): boolean {
  if (!shp.actual_arrival) return shp.status !== "delayed";
  return Date.parse(shp.actual_arrival) <= Date.parse(shp.sla_deadline);
}

function hoursBetween(startIso: string, endIso: string): number {
  return Math.max(0, (Date.parse(endIso) - Date.parse(startIso)) / 3_600_000);
}

function round(val: number, decimals = 2): number {
  const factor = 10 ** decimals;
  return Math.round(val * factor) / factor;
}

export function analyzeFleetTelemetry(
  shipments: ShipmentRecord[],
  pings: TelemetryPing[],
): CopilotBriefing {
  const pingsByShipment = new Map<string, TelemetryPing[]>();
  for (const ping of pings) {
    const list = pingsByShipment.get(ping.shipment_id) ?? [];
    list.push(ping);
    pingsByShipment.set(ping.shipment_id, list);
  }

  const shipmentsByRoute = new Map<string, ShipmentRecord[]>();
  for (const shp of shipments) {
    const list = shipmentsByRoute.get(shp.route_id) ?? [];
    list.push(shp);
    shipmentsByRoute.set(shp.route_id, list);
  }

  const routeMetrics: RouteMetrics[] = [];
  for (const [routeId, routeShipments] of [...shipmentsByRoute.entries()].sort((a, b) =>
    a[0].localeCompare(b[0]),
  )) {
    const first = routeShipments[0];
    let totalDistance = 0;
    let plannedDistance = 0;
    let activeHours = 0;
    let idleHours = 0;
    let dwellHoursTotal = 0;
    let fuelConsumed = 0;
    let idleFuelWaste = 0;
    let idleFuelCost = 0;
    const speedSamples: number[] = [];
    let maxSpeed = 0;
    let onTimeCount = 0;
    let expectedKplSum = 0;

    for (const shp of routeShipments) {
      plannedDistance += shp.planned_distance_km;
      expectedKplSum += shp.expected_km_per_liter;
      if (isOnTime(shp)) onTimeCount += 1;

      const ordered = [...(pingsByShipment.get(shp.shipment_id) ?? [])].sort(
        (a, b) => Date.parse(a.timestamp) - Date.parse(b.timestamp),
      );

      let shpDist = 0;
      let shpActive = 0;
      let shpIdle = 0;
      let shpDwell = 0;
      let shpFuel = 0;
      const positiveSpeeds = ordered.filter((p) => p.speed_kmh > 0).map((p) => p.speed_kmh);
      for (const p of ordered) maxSpeed = Math.max(maxSpeed, p.speed_kmh);

      for (let i = 1; i < ordered.length; i += 1) {
        const prev = ordered[i - 1];
        const curr = ordered[i];
        const dt = hoursBetween(prev.timestamp, curr.timestamp);
        shpDist += haversineKm(prev.lat, prev.lon, curr.lat, curr.lon);
        const drop = prev.fuel_liters_remaining - curr.fuel_liters_remaining;
        if (drop > 0) shpFuel += drop;

        if (curr.engine_on && curr.speed_kmh <= IDLE_SPEED_THRESHOLD_KMH) {
          shpIdle += dt;
        } else if (curr.engine_on) {
          shpActive += dt;
        }

        if ((prev.dwell_zone || curr.dwell_zone) && curr.speed_kmh <= IDLE_SPEED_THRESHOLD_KMH) {
          shpDwell += dt;
        }
      }

      if (shpDwell === 0 && ordered.length >= 2 && ordered[0].dwell_zone && ordered[0].speed_kmh <= IDLE_SPEED_THRESHOLD_KMH) {
        shpDwell += Math.min(0.25, hoursBetween(ordered[0].timestamp, ordered[1].timestamp) * 0.5);
      }

      totalDistance += shpDist > 0 ? shpDist : shp.planned_distance_km;
      activeHours += shpActive;
      idleHours += shpIdle;
      dwellHoursTotal += shpDwell;
      fuelConsumed += shpFuel;
      const waste = Math.min(shpFuel, shpIdle * IDLE_BURN_LPH);
      idleFuelWaste += waste;
      idleFuelCost += waste * shp.fuel_cost_per_liter_idr;
      if (positiveSpeeds.length > 0) {
        speedSamples.push(positiveSpeeds.reduce((acc, s) => acc + s, 0) / positiveSpeeds.length);
      }
    }

    const count = routeShipments.length;
    const totalHours = activeHours + idleHours;
    const idleRatioPct = totalHours > 0 ? (idleHours / totalHours) * 100 : 0;
    const actualKpl = fuelConsumed > 0 ? totalDistance / fuelConsumed : 0;
    const avgExpectedKpl = count > 0 ? expectedKplSum / count : 3.2;
    const onTimeRatePct = count > 0 ? (onTimeCount / count) * 100 : 0;
    const avgDwell = count > 0 ? dwellHoursTotal / count : 0;
    const avgSpeed = speedSamples.length > 0 ? speedSamples.reduce((a, b) => a + b, 0) / speedSamples.length : 0;

    const fuelRatio = avgExpectedKpl > 0 ? Math.min(1.1, actualKpl / avgExpectedKpl) : 1;
    const fuelScore = Math.min(100, fuelRatio * 100);
    const idleScore = Math.max(0, 100 - idleRatioPct * 1.5);
    const efficiency = Math.max(0, Math.min(100, 0.45 * onTimeRatePct + 0.3 * fuelScore + 0.25 * idleScore));

    routeMetrics.push({
      route_id: routeId,
      origin: first.origin,
      destination: first.destination,
      shipment_count: count,
      total_distance_km: round(totalDistance),
      planned_distance_km: round(plannedDistance),
      avg_speed_kmh: round(avgSpeed),
      max_speed_kmh: round(maxSpeed),
      idle_hours: round(idleHours),
      active_hours: round(activeHours),
      idle_ratio_pct: round(idleRatioPct),
      fuel_consumed_liters: round(fuelConsumed),
      actual_km_per_liter: round(actualKpl),
      idle_fuel_waste_liters: round(idleFuelWaste),
      idle_fuel_cost_idr: round(idleFuelCost, 0),
      on_time_rate_pct: round(onTimeRatePct),
      avg_dwell_hours: round(avgDwell),
      route_efficiency_score: round(efficiency, 1),
    });
  }

  const anomalies = detectAnomalies(shipments, pingsByShipment);
  const scorSummary = computeScor(shipments, pingsByShipment, routeMetrics, anomalies);

  const worstRoute = [...routeMetrics].sort((a, b) => a.route_efficiency_score - b.route_efficiency_score)[0];
  const bestRoute = [...routeMetrics].sort((a, b) => b.route_efficiency_score - a.route_efficiency_score)[0];
  const highestIdle = [...routeMetrics].sort((a, b) => b.idle_fuel_cost_idr - a.idle_fuel_cost_idr)[0];

  const priorities: string[] = [];
  for (const alert of anomalies.filter((a) => a.severity === "critical" || a.severity === "high").slice(0, 3)) {
    priorities.push(`[${alert.severity.toUpperCase()}] ${alert.shipment_id} (${alert.vehicle_id}): ${alert.reason}`);
  }
  if (highestIdle && highestIdle.idle_fuel_cost_idr > 0) {
    priorities.push(
      `Curb idle waste on ${highestIdle.route_id} (IDR ${highestIdle.idle_fuel_cost_idr.toLocaleString("en-US")} across ${highestIdle.idle_hours} hrs).`,
    );
  }

  return {
    headline: `SCOR Index ${scorSummary.overall_scor_index}/100 | POF ${scorSummary.perfect_order_fulfillment_pct}% | ${scorSummary.total_anomalies} anomalies (${scorSummary.critical_anomalies} critical)`,
    scor_summary: scorSummary,
    route_metrics: routeMetrics,
    anomalies,
    top_priorities: priorities,
    narrative_summary:
      `Processed ${scorSummary.total_shipments} East Java corridors with ${scorSummary.perfect_order_fulfillment_pct}% Perfect Order Fulfillment ` +
      `and ${scorSummary.fleet_utilization_pct}% fleet utilization. ` +
      (bestRoute && worstRoute
        ? `Best corridor: ${bestRoute.route_id} (${bestRoute.route_efficiency_score}/100). Priority focus: ${worstRoute.route_id} (${worstRoute.route_efficiency_score}/100).`
        : ""),
  };
}

function detectAnomalies(
  shipments: ShipmentRecord[],
  pingsByShipment: Map<string, TelemetryPing[]>,
): AnomalyAlert[] {
  const alerts: AnomalyAlert[] = [];
  let counter = 1;

  const pushAlert = (
    shp: ShipmentRecord,
    anomaly_type: string,
    severity: AnomalySeverity,
    score: number,
    timestamp: string,
    metric_value: number,
    threshold_value: number,
    reason: string,
    recommended_action: string,
  ) => {
    alerts.push({
      alert_id: `ANM-${String(counter++).padStart(4, "0")}`,
      shipment_id: shp.shipment_id,
      vehicle_id: shp.vehicle_id,
      route_id: shp.route_id,
      anomaly_type,
      severity,
      score: round(Math.min(100, Math.max(0, score)), 1),
      timestamp,
      metric_value: round(metric_value),
      threshold_value: round(threshold_value),
      reason,
      recommended_action,
    });
  };

  for (const shp of shipments) {
    const ordered = [...(pingsByShipment.get(shp.shipment_id) ?? [])].sort(
      (a, b) => Date.parse(a.timestamp) - Date.parse(b.timestamp),
    );
    if (ordered.length === 0) continue;

    const maxDev = ordered.reduce((best, p) => (p.corridor_deviation_km > best.corridor_deviation_km ? p : best), ordered[0]);
    if (maxDev.corridor_deviation_km > shp.corridor_radius_km) {
      const ratio = maxDev.corridor_deviation_km / Math.max(0.1, shp.corridor_radius_km);
      pushAlert(
        shp,
        "route_deviation",
        ratio >= 1.5 ? "high" : "medium",
        55 + (ratio - 1) * 35,
        maxDev.timestamp,
        maxDev.corridor_deviation_km,
        shp.corridor_radius_km,
        `Vehicle ${shp.vehicle_id} drifted ${maxDev.corridor_deviation_km.toFixed(1)} km outside ${shp.route_id} corridor.`,
        "Confirm toll/arterial detour with driver and re-verify ETA.",
      );
    }

    const fastest = ordered.reduce((best, p) => (p.speed_kmh > best.speed_kmh ? p : best), ordered[0]);
    if (fastest.speed_kmh > shp.speed_limit_kmh) {
      const excess = fastest.speed_kmh - shp.speed_limit_kmh;
      pushAlert(
        shp,
        "overspeed",
        excess >= 15 ? "high" : "medium",
        52 + excess * 1.8,
        fastest.timestamp,
        fastest.speed_kmh,
        shp.speed_limit_kmh,
        `Recorded ${fastest.speed_kmh.toFixed(1)} km/h on ${shp.route_id} (limit ${shp.speed_limit_kmh.toFixed(1)} km/h).`,
        "Issue in-cab speed coaching alert and review driver safety score.",
      );
    }

    if (shp.target_temp_min_c !== null && shp.target_temp_max_c !== null) {
      const minT = shp.target_temp_min_c;
      const maxT = shp.target_temp_max_c;
      const excursions = ordered.filter(
        (p) => p.cargo_temp_c !== null && (p.cargo_temp_c < minT || p.cargo_temp_c > maxT),
      );
      if (excursions.length > 0) {
        const worst = excursions.reduce((best, p) => {
          const dBest = Math.max((best.cargo_temp_c ?? 0) - maxT, minT - (best.cargo_temp_c ?? 0));
          const dCurr = Math.max((p.cargo_temp_c ?? 0) - maxT, minT - (p.cargo_temp_c ?? 0));
          return dCurr > dBest ? p : best;
        }, excursions[0]);
        const temp = worst.cargo_temp_c ?? 0;
        const delta = Math.max(temp - maxT, minT - temp);
        pushAlert(
          shp,
          "cold_chain_excursion",
          delta >= 2.5 ? "critical" : "high",
          74 + delta * 5,
          worst.timestamp,
          temp,
          temp > maxT ? maxT : minT,
          `Cargo temperature reached ${temp.toFixed(1)}°C outside target [${minT.toFixed(1)}°C, ${maxT.toFixed(1)}°C].`,
          "Inspect reefer compressor/door seal immediately and quarantine affected pallets.",
        );
      }
    }

    let unscheduledIdle = 0;
    let idleTs = ordered[0].timestamp;
    let distKm = 0;
    let fuelUsed = 0;
    for (let i = 1; i < ordered.length; i += 1) {
      const prev = ordered[i - 1];
      const curr = ordered[i];
      const dt = hoursBetween(prev.timestamp, curr.timestamp);
      distKm += haversineKm(prev.lat, prev.lon, curr.lat, curr.lon);
      const drop = prev.fuel_liters_remaining - curr.fuel_liters_remaining;
      if (drop > 0) fuelUsed += drop;
      if (curr.engine_on && curr.speed_kmh <= IDLE_SPEED_THRESHOLD_KMH && !curr.dwell_zone) {
        unscheduledIdle += dt;
        idleTs = curr.timestamp;
      }
    }

    if (unscheduledIdle > 0.5) {
      pushAlert(
        shp,
        "excessive_idle",
        unscheduledIdle >= 1.0 ? "high" : "medium",
        58 + unscheduledIdle * 24,
        idleTs,
        unscheduledIdle,
        0.5,
        `Engine idled for ${unscheduledIdle.toFixed(2)} hrs outside authorized dwell zones on ${shp.route_id}.`,
        "Contact driver for staging/congestion cause and enforce engine-off idle policy.",
      );
    }

    if (fuelUsed > 0 && distKm > 5) {
      const actualKpl = distKm / fuelUsed;
      const minKpl = shp.expected_km_per_liter * 0.72;
      if (actualKpl < minKpl) {
        const deficitPct = (1 - actualKpl / shp.expected_km_per_liter) * 100;
        pushAlert(
          shp,
          "fuel_efficiency_drop",
          deficitPct >= 40 ? "high" : "medium",
          55 + deficitPct * 0.8,
          ordered[ordered.length - 1].timestamp,
          actualKpl,
          minKpl,
          `Observed ${actualKpl.toFixed(2)} km/L vs expected ${shp.expected_km_per_liter.toFixed(2)} km/L.`,
          "Audit fuel tank receipts and schedule injector check.",
        );
      }
    }

    if (!isOnTime(shp)) {
      const delayHrs = shp.actual_arrival ? hoursBetween(shp.sla_deadline, shp.actual_arrival) : 0;
      pushAlert(
        shp,
        "sla_delay",
        delayHrs >= 0.75 || !shp.damage_free ? "high" : "medium",
        60 + delayHrs * 25,
        shp.actual_arrival ?? ordered[ordered.length - 1].timestamp,
        delayHrs,
        0,
        `Shipment arrived ${delayHrs.toFixed(2)} hrs past SLA deadline (${shp.origin} -> ${shp.destination}).`,
        "Rebalance departure dispatch buffer and review port gate congestion window.",
      );
    }
  }

  const rank: Record<AnomalySeverity, number> = { critical: 0, high: 1, medium: 2, low: 3 };
  return alerts.sort((a, b) => rank[a.severity] - rank[b.severity] || b.score - a.score);
}

function computeScor(
  shipments: ShipmentRecord[],
  pingsByShipment: Map<string, TelemetryPing[]>,
  routeMetrics: RouteMetrics[],
  anomalies: AnomalyAlert[],
): ScorSummary {
  const n = shipments.length;
  if (n === 0) {
    return {
      perfect_order_fulfillment_pct: 0,
      on_time_in_full_pct: 0,
      damage_free_delivery_pct: 0,
      order_fulfillment_cycle_hours: 0,
      avg_dwell_hours: 0,
      reroute_agility_score: 0,
      cost_per_km_idr: 0,
      total_fuel_cost_idr: 0,
      idle_waste_cost_idr: 0,
      fleet_utilization_pct: 0,
      overall_scor_index: 0,
      total_shipments: 0,
      total_anomalies: 0,
      critical_anomalies: 0,
    };
  }

  let otif = 0;
  let dmgFree = 0;
  let perfect = 0;
  let opCost = 0;
  const cycles: number[] = [];

  for (const shp of shipments) {
    const onTime = isOnTime(shp);
    const inFull = shp.cargo_units_delivered >= shp.cargo_units_ordered;
    if (onTime && inFull) otif += 1;
    if (shp.damage_free) dmgFree += 1;
    if (onTime && inFull && shp.damage_free) perfect += 1;
    opCost += shp.operating_cost_idr;

    const ordered = [...(pingsByShipment.get(shp.shipment_id) ?? [])].sort(
      (a, b) => Date.parse(a.timestamp) - Date.parse(b.timestamp),
    );
    if (ordered.length > 0 && shp.actual_arrival) {
      cycles.push(hoursBetween(ordered[0].timestamp, shp.actual_arrival));
    } else {
      cycles.push(shp.planned_duration_hours);
    }
  }

  const totalDist = routeMetrics.reduce((a, r) => a + r.total_distance_km, 0);
  const activeHrs = routeMetrics.reduce((a, r) => a + r.active_hours, 0);
  const idleHrs = routeMetrics.reduce((a, r) => a + r.idle_hours, 0);
  const idleWasteCost = routeMetrics.reduce((a, r) => a + r.idle_fuel_cost_idr, 0);
  const avgFuelPrice = shipments.reduce((a, s) => a + s.fuel_cost_per_liter_idr, 0) / n;
  const totalFuelCost = routeMetrics.reduce((a, r) => a + r.fuel_consumed_liters, 0) * avgFuelPrice;

  const pofPct = (perfect / n) * 100;
  const otifPct = (otif / n) * 100;
  const dmgFreePct = (dmgFree / n) * 100;
  const avgCycle = cycles.reduce((a, b) => a + b, 0) / cycles.length;
  const avgDwell = routeMetrics.reduce((a, r) => a + r.avg_dwell_hours * r.shipment_count, 0) / n;
  const utilPct = activeHrs + idleHrs > 0 ? (activeHrs / (activeHrs + idleHrs)) * 100 : 0;
  const costPerKm = totalDist > 0 ? (opCost || totalFuelCost) / totalDist : 0;

  const critCount = anomalies.filter((a) => a.severity === "critical").length;
  const highCount = anomalies.filter((a) => a.severity === "high").length;
  const agility = Math.max(0, Math.min(100, 100 - critCount * 15 - highCount * 6 - (100 - utilPct) * 0.25));
  const respScore = Math.max(0, Math.min(100, 100 - Math.max(0, avgCycle - 1.5) * 12));
  const costEff = Math.max(0, Math.min(100, 100 - (idleWasteCost / Math.max(1, totalFuelCost)) * 150));
  const overall = 0.3 * pofPct + 0.2 * respScore + 0.15 * agility + 0.15 * costEff + 0.2 * utilPct;

  return {
    perfect_order_fulfillment_pct: round(pofPct, 1),
    on_time_in_full_pct: round(otifPct, 1),
    damage_free_delivery_pct: round(dmgFreePct, 1),
    order_fulfillment_cycle_hours: round(avgCycle, 2),
    avg_dwell_hours: round(avgDwell, 2),
    reroute_agility_score: round(agility, 1),
    cost_per_km_idr: round(costPerKm, 0),
    total_fuel_cost_idr: round(totalFuelCost, 0),
    idle_waste_cost_idr: round(idleWasteCost, 0),
    fleet_utilization_pct: round(utilPct, 1),
    overall_scor_index: round(overall, 1),
    total_shipments: n,
    total_anomalies: anomalies.length,
    critical_anomalies: critCount,
  };
}

export function answerCopilotQuery(briefing: CopilotBriefing, question: string): string {
  const q = question.trim().toLowerCase();
  if (!q) return briefing.narrative_summary;

  if (/idle|fuel|waste|solar|bbm|cost/.test(q)) {
    const worstIdle = [...briefing.route_metrics].sort((a, b) => b.idle_fuel_cost_idr - a.idle_fuel_cost_idr)[0];
    return (
      `Total fleet fuel cost is IDR ${briefing.scor_summary.total_fuel_cost_idr.toLocaleString("en-US")}, ` +
      `with IDR ${briefing.scor_summary.idle_waste_cost_idr.toLocaleString("en-US")} lost to idling. ` +
      (worstIdle
        ? `Highest idle waste is on ${worstIdle.route_id} (${worstIdle.idle_hours} hrs, IDR ${worstIdle.idle_fuel_cost_idr.toLocaleString("en-US")}).`
        : "")
    );
  }

  if (/cold|temp|suhu|reefer|critical|kritis/.test(q)) {
    const alerts = briefing.anomalies.filter(
      (a) => a.severity === "critical" || a.anomaly_type === "cold_chain_excursion",
    );
    if (alerts.length === 0) return "No critical or cold-chain temperature alerts are active.";
    return alerts.map((a) => `${a.shipment_id} (${a.vehicle_id}): ${a.reason} -> ${a.recommended_action}`).join(" | ");
  }

  if (/scor|otif|reliability|sla|performa|summary/.test(q)) {
    const s = briefing.scor_summary;
    return `SCOR Index ${s.overall_scor_index}/100 | POF ${s.perfect_order_fulfillment_pct}% | OTIF ${s.on_time_in_full_pct}% | Cycle ${s.order_fulfillment_cycle_hours} hrs | Cost/km IDR ${s.cost_per_km_idr.toLocaleString("en-US")}.`;
  }

  if (/route|corridor|rute|best|worst|delay|lambat/.test(q)) {
    const sorted = [...briefing.route_metrics].sort((a, b) => a.route_efficiency_score - b.route_efficiency_score);
    const worst = sorted[0];
    const best = sorted[sorted.length - 1];
    return worst && best
      ? `Lowest corridor: ${worst.route_id} (${worst.route_efficiency_score}/100, OT ${worst.on_time_rate_pct}%). Top corridor: ${best.route_id} (${best.route_efficiency_score}/100).`
      : "No route metrics available.";
  }

  return `${briefing.headline}. ${briefing.narrative_summary}`;
}
