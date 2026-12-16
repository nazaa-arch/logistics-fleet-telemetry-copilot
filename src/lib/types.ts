export interface TelemetryPing {
  vehicle_id: string;
  shipment_id: string;
  timestamp: string;
  lat: number;
  lon: number;
  speed_kmh: number;
  fuel_liters_remaining: number;
  engine_on: boolean;
  cargo_temp_c: number | null;
  corridor_deviation_km: number;
  dwell_zone: string;
}

export interface ShipmentRecord {
  shipment_id: string;
  vehicle_id: string;
  route_id: string;
  origin: string;
  destination: string;
  planned_distance_km: number;
  planned_duration_hours: number;
  sla_deadline: string;
  actual_arrival: string | null;
  status: "delivered" | "in_transit" | "delayed" | "damaged";
  cargo_type: "general" | "cold_chain" | "container" | "fmcg";
  target_temp_min_c: number | null;
  target_temp_max_c: number | null;
  expected_km_per_liter: number;
  speed_limit_kmh: number;
  corridor_radius_km: number;
  cargo_units_ordered: number;
  cargo_units_delivered: number;
  damage_free: boolean;
  fuel_cost_per_liter_idr: number;
  operating_cost_idr: number;
}

export interface RouteMetrics {
  route_id: string;
  origin: string;
  destination: string;
  shipment_count: number;
  total_distance_km: number;
  planned_distance_km: number;
  avg_speed_kmh: number;
  max_speed_kmh: number;
  idle_hours: number;
  active_hours: number;
  idle_ratio_pct: number;
  fuel_consumed_liters: number;
  actual_km_per_liter: number;
  idle_fuel_waste_liters: number;
  idle_fuel_cost_idr: number;
  on_time_rate_pct: number;
  avg_dwell_hours: number;
  route_efficiency_score: number;
}

export type AnomalySeverity = "critical" | "high" | "medium" | "low";

export interface AnomalyAlert {
  alert_id: string;
  shipment_id: string;
  vehicle_id: string;
  route_id: string;
  anomaly_type: string;
  severity: AnomalySeverity;
  score: number;
  timestamp: string;
  metric_value: number;
  threshold_value: number;
  reason: string;
  recommended_action: string;
}

export interface ScorSummary {
  perfect_order_fulfillment_pct: number;
  on_time_in_full_pct: number;
  damage_free_delivery_pct: number;
  order_fulfillment_cycle_hours: number;
  avg_dwell_hours: number;
  reroute_agility_score: number;
  cost_per_km_idr: number;
  total_fuel_cost_idr: number;
  idle_waste_cost_idr: number;
  fleet_utilization_pct: number;
  overall_scor_index: number;
  total_shipments: number;
  total_anomalies: number;
  critical_anomalies: number;
}

export interface CopilotBriefing {
  headline: string;
  scor_summary: ScorSummary;
  route_metrics: RouteMetrics[];
  anomalies: AnomalyAlert[];
  top_priorities: string[];
  narrative_summary: string;
}
