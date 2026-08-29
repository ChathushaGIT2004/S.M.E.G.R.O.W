from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler


class InventoryMovementService:
    """M18 - FAST/NORMAL/SLOW/DEAD inventory movement intelligence.

    All temporal features are normalised to UTC before arithmetic. This avoids
    pandas errors when backend records contain a mixture of timezone-aware and
    timezone-naive datetime values.
    """

    def __init__(self, adapter=None):
        if adapter is None:
            from ml.core.backend_client import SMEGROWDataAdapter

            adapter = SMEGROWDataAdapter()
        self.adapter = adapter

    @staticmethod
    def _utc_timestamp(value) -> pd.Timestamp:
        """Convert one datetime-like value to a timezone-aware UTC Timestamp.

        Invalid or missing values become ``pd.NaT``. ``utc=True`` safely handles
        naive datetimes, offset-aware datetimes, ISO strings and pandas
        timestamps using one consistent timezone for later subtraction.
        """
        if value is None:
            return pd.NaT
        try:
            return pd.to_datetime(value, errors="coerce", utc=True)
        except (TypeError, ValueError, OverflowError):
            return pd.NaT

    @staticmethod
    def _normalise_datetime_column(
        frame: pd.DataFrame,
        column: str,
    ) -> pd.DataFrame:
        """Return a copy with ``column`` parsed as UTC-aware datetimes."""
        if frame is None or frame.empty:
            return pd.DataFrame() if frame is None else frame.copy()

        result = frame.copy()
        if column not in result.columns:
            result[column] = pd.NaT
        result[column] = pd.to_datetime(
            result[column],
            errors="coerce",
            utc=True,
        )
        return result

    @staticmethod
    def _safe_day_difference(
        today: pd.Timestamp,
        timestamp,
        fallback: int,
    ) -> int:
        """Return non-negative whole days between ``today`` and ``timestamp``."""
        value = InventoryMovementService._utc_timestamp(timestamp)
        if pd.isna(value):
            return int(fallback)

        difference = int((today - value.normalize()).days)
        return max(0, difference)

    @staticmethod
    def _sum_since(
        lines: pd.DataFrame,
        inventory_id: int,
        cutoff: pd.Timestamp,
    ) -> float:
        if lines is None or lines.empty:
            return 0.0

        x = lines[
            (lines["inventory_id"] == inventory_id)
            & (lines["date"] >= cutoff)
        ]
        return float(
            pd.to_numeric(x["quantity"], errors="coerce")
            .fillna(0)
            .sum()
        )

    @staticmethod
    def _sales_days(
        lines: pd.DataFrame,
        inventory_id: int,
        cutoff: pd.Timestamp,
    ) -> int:
        if lines is None or lines.empty:
            return 0

        x = lines[
            (lines["inventory_id"] == inventory_id)
            & (lines["date"] >= cutoff)
        ]
        return int(x["date"].dt.normalize().nunique())

    def _base_features(
        self,
        db,
        business_id: int,
        lookback_days: int,
    ) -> pd.DataFrame:
        inv = self.adapter.get_inventory_items(db, business_id)
        lines = self.adapter.get_business_sales_lines(
            db,
            business_id,
            days=lookback_days,
        )
        movements = self.adapter.get_stock_movements(
            db,
            business_id,
            days=lookback_days,
        )

        if inv is None or inv.empty:
            return pd.DataFrame()

        # IMPORTANT: all date arithmetic in M18 uses UTC-aware timestamps.
        today = pd.Timestamp.now(tz="UTC").normalize()

        # -----------------------------
        # Sales history
        # -----------------------------
        if lines is None:
            lines = pd.DataFrame()

        if not lines.empty:
            lines = self._normalise_datetime_column(lines, "date")

            if "inventory_id" not in lines.columns:
                lines["inventory_id"] = np.nan
            if "quantity" not in lines.columns:
                lines["quantity"] = 0.0

            lines["inventory_id"] = pd.to_numeric(
                lines["inventory_id"],
                errors="coerce",
            )
            lines = lines.dropna(subset=["date", "inventory_id"])
            lines["inventory_id"] = lines["inventory_id"].astype(int)

        # -----------------------------
        # Stock movement history
        # -----------------------------
        if movements is None:
            movements = pd.DataFrame()

        if not movements.empty:
            movements = self._normalise_datetime_column(
                movements,
                "movement_date",
            )

            if "inventory_id" not in movements.columns:
                movements["inventory_id"] = np.nan
            if "movement_type" not in movements.columns:
                movements["movement_type"] = ""

            movements["inventory_id"] = pd.to_numeric(
                movements["inventory_id"],
                errors="coerce",
            )
            movements = movements.dropna(
                subset=["movement_date", "inventory_id"]
            )
            movements["inventory_id"] = movements["inventory_id"].astype(int)

        rows: list[dict] = []

        for r in inv.itertuples(index=False):
            try:
                iid = int(r.inventory_id)
            except (TypeError, ValueError):
                continue

            item_lines = (
                lines[lines["inventory_id"] == iid]
                if not lines.empty
                else pd.DataFrame()
            )

            last_sale = (
                item_lines["date"].max()
                if not item_lines.empty
                else pd.NaT
            )
            days_since_sale = self._safe_day_difference(
                today,
                last_sale,
                int(lookback_days + 1),
            )

            created = self._utc_timestamp(
                getattr(r, "created_at", None)
            )
            inventory_age = self._safe_day_difference(
                today,
                created,
                int(lookback_days),
            )

            item_moves = (
                movements[movements["inventory_id"] == iid]
                if not movements.empty
                else pd.DataFrame()
            )

            incoming = (
                item_moves[
                    item_moves["movement_type"]
                    .astype(str)
                    .str.upper()
                    .eq("IN")
                ]
                if not item_moves.empty
                else pd.DataFrame()
            )

            last_in = (
                incoming["movement_date"].max()
                if not incoming.empty
                else pd.NaT
            )
            days_since_in = self._safe_day_difference(
                today,
                last_in,
                inventory_age,
            )

            u7 = self._sum_since(
                lines,
                iid,
                today - pd.Timedelta(days=7),
            )
            u30 = self._sum_since(
                lines,
                iid,
                today - pd.Timedelta(days=30),
            )
            u90 = self._sum_since(
                lines,
                iid,
                today - pd.Timedelta(days=90),
            )
            u180 = self._sum_since(
                lines,
                iid,
                today - pd.Timedelta(days=180),
            )

            sd30 = self._sales_days(
                lines,
                iid,
                today - pd.Timedelta(days=30),
            )
            sd90 = self._sales_days(
                lines,
                iid,
                today - pd.Timedelta(days=90),
            )

            avg30 = u30 / 30.0
            avg90 = u90 / 90.0

            try:
                current = int(getattr(r, "current_stock", 0) or 0)
            except (TypeError, ValueError):
                current = 0

            current = max(0, current)

            cover = (
                current / avg30
                if avg30 > 0
                else (999.0 if current > 0 else 0.0)
            )
            turnover90 = u90 / max(current + (u90 / 2.0), 1.0)
            trend = (
                avg30 / avg90
                if avg90 > 0
                else (2.0 if avg30 > 0 else 0.0)
            )

            try:
                cost_price = float(getattr(r, "cost_price", 0) or 0)
            except (TypeError, ValueError):
                cost_price = 0.0

            value = current * max(0.0, cost_price)

            rows.append(
                {
                    "inventory_id": iid,
                    "name": getattr(r, "name", None),
                    "inventory_type": getattr(r, "inventory_type", None),
                    "current_stock": current,
                    "stock_value_lkr": round(value, 2),
                    "inventory_age_days": inventory_age,
                    "days_since_last_sale": days_since_sale,
                    "days_since_last_stock_in": days_since_in,
                    "units_7d": round(u7, 3),
                    "units_30d": round(u30, 3),
                    "units_90d": round(u90, 3),
                    "units_180d": round(u180, 3),
                    "sales_days_30d": sd30,
                    "sales_days_90d": sd90,
                    "avg_daily_30d": round(avg30, 4),
                    "avg_daily_90d": round(avg90, 4),
                    "demand_trend_ratio": round(trend, 4),
                    "stock_cover_days": round(cover, 2),
                    "turnover_90d": round(turnover90, 4),
                }
            )

        return pd.DataFrame(rows)

    @staticmethod
    def _rule(row) -> tuple[str, str]:
        age = int(row.inventory_age_days)
        recency = int(row.days_since_last_sale)
        u30 = float(row.units_30d)
        u90 = float(row.units_90d)
        sales_days = int(row.sales_days_30d)
        cover = float(row.stock_cover_days)
        current = int(row.current_stock)
        avg30 = float(row.avg_daily_30d)
        avg90 = float(row.avg_daily_90d)

        if age < 30 and u30 <= 0:
            return (
                "NORMAL",
                "COLD_START: item is too new to classify as dead stock.",
            )

        if current > 0 and age >= 90 and (recency >= 90 or u90 <= 0):
            return (
                "DEAD_STOCK",
                "No meaningful sale for about 90 days while stock remains on hand.",
            )

        if current > 0 and (
            recency >= 30
            or (cover > 90 and u30 <= max(2.0, u90 * 0.20))
        ):
            return (
                "SLOW_MOVING",
                "Recent sales velocity is low relative to stock held.",
            )

        rising = avg30 >= max(0.35, avg90 * 1.20)
        frequent = sales_days >= 6
        tight_cover = 0 < cover <= 30

        if u30 > 0 and (
            (rising and frequent)
            or (tight_cover and sales_days >= 4)
        ):
            return (
                "FAST_MOVING",
                "Recent sales are frequent or stock cover is relatively tight.",
            )

        return (
            "NORMAL",
            "Sales and stock movement are within the normal operating range.",
        )

    @staticmethod
    def _cluster_labels(df: pd.DataFrame) -> dict[int, str]:
        if len(df) < 12:
            return {}

        feature_cols = [
            "units_30d",
            "units_90d",
            "sales_days_30d",
            "days_since_last_sale",
            "stock_cover_days",
            "turnover_90d",
        ]
        x = df[feature_cols].copy()
        x["days_since_last_sale"] = x["days_since_last_sale"].clip(
            upper=365
        )
        x["stock_cover_days"] = x["stock_cover_days"].clip(upper=365)

        for c in ["units_30d", "units_90d", "stock_cover_days"]:
            x[c] = np.log1p(
                pd.to_numeric(x[c], errors="coerce")
                .fillna(0)
                .clip(lower=0)
            )

        if x.nunique().sum() <= len(feature_cols):
            return {}

        scaled = StandardScaler().fit_transform(x)
        n_clusters = min(4, max(2, len(df) // 4))

        model = KMeans(
            n_clusters=n_clusters,
            random_state=42,
            n_init=20,
        )
        clusters = model.fit_predict(scaled)

        tmp = df.copy()
        tmp["cluster"] = clusters

        scores: dict[int, float] = {}
        for cid, g in tmp.groupby("cluster"):
            movement_score = (
                float(g["avg_daily_30d"].mean()) * 2.0
                + float(g["sales_days_30d"].mean()) / 10.0
                + float(g["turnover_90d"].mean())
                - min(float(g["days_since_last_sale"].mean()), 180.0)
                / 90.0
                - min(float(g["stock_cover_days"].mean()), 180.0)
                / 180.0
            )
            scores[int(cid)] = movement_score

        ranked = sorted(scores, key=scores.get)
        names = [
            "DEAD_STOCK",
            "SLOW_MOVING",
            "NORMAL",
            "FAST_MOVING",
        ]

        if len(ranked) == 2:
            names = ["SLOW_MOVING", "FAST_MOVING"]
        elif len(ranked) == 3:
            names = ["SLOW_MOVING", "NORMAL", "FAST_MOVING"]

        mapping = {
            cid: names[i]
            for i, cid in enumerate(ranked)
        }

        return {
            int(row.inventory_id): mapping[int(row.cluster)]
            for row in tmp[["inventory_id", "cluster"]].itertuples(
                index=False
            )
        }

    def analyze(
        self,
        db,
        *,
        business_id: int,
        lookback_days: int = 365,
        inventory_id: int | None = None,
        max_items: int = 100,
    ):
        df = self._base_features(db, business_id, lookback_days)

        if df.empty:
            return {
                "available": False,
                "business_id": business_id,
                "reason": "No active inventory items are available.",
                "items": [],
            }

        if inventory_id is not None:
            df = df[
                df["inventory_id"] == int(inventory_id)
            ].copy()
            if df.empty:
                raise ValueError(
                    f"Inventory {inventory_id} not found for business "
                    f"{business_id}."
                )

        df = df.head(int(max_items)).copy()
        cluster_map = self._cluster_labels(df)
        items: list[dict] = []

        for row in df.itertuples(index=False):
            base, reason = self._rule(row)
            cluster = cluster_map.get(int(row.inventory_id))
            final = base

            # Keep hard dead-stock evidence deterministic. For other products,
            # clustering acts as a second opinion, not an unconditional override.
            if base != "DEAD_STOCK" and cluster:
                if base == "NORMAL" and cluster in {
                    "FAST_MOVING",
                    "SLOW_MOVING",
                }:
                    final = cluster
                elif (
                    base == "SLOW_MOVING"
                    and cluster == "DEAD_STOCK"
                    and row.days_since_last_sale >= 60
                ):
                    final = "DEAD_STOCK"

            action = {
                "FAST_MOVING": (
                    "Protect availability; monitor reorder timing closely."
                ),
                "NORMAL": (
                    "Maintain normal replenishment and continue monitoring demand."
                ),
                "SLOW_MOVING": (
                    "Reduce replenishment and consider targeted promotion or "
                    "smaller order quantities."
                ),
                "DEAD_STOCK": (
                    "Avoid replenishment; consider clearance, bundling, "
                    "return-to-supplier, or write-down review."
                ),
            }[final]

            item = {
                key: (value.item() if hasattr(value, "item") else value)
                for key, value in row._asdict().items()
            }
            item.update(
                {
                    "movement_class": final,
                    "rule_class": base,
                    "cluster_class": cluster,
                    "reason": reason,
                    "recommended_action": action,
                }
            )
            items.append(item)

        order = {
            "DEAD_STOCK": 0,
            "SLOW_MOVING": 1,
            "FAST_MOVING": 2,
            "NORMAL": 3,
        }
        items.sort(
            key=lambda x: (
                order.get(x["movement_class"], 9),
                -float(x.get("stock_value_lkr") or 0),
            )
        )

        counts = {
            key: sum(
                1
                for x in items
                if x["movement_class"] == key
            )
            for key in [
                "FAST_MOVING",
                "NORMAL",
                "SLOW_MOVING",
                "DEAD_STOCK",
            ]
        }

        at_risk_value = sum(
            float(x.get("stock_value_lkr") or 0)
            for x in items
            if x["movement_class"] in {
                "SLOW_MOVING",
                "DEAD_STOCK",
            }
        )

        classified_history = sum(
            1
            for x in items
            if int(x.get("inventory_age_days") or 0) >= 30
        )
        confidence = min(
            0.92,
            0.45
            + 0.45 * (classified_history / max(len(items), 1)),
        )

        return {
            "available": True,
            "business_id": business_id,
            "lookback_days": int(lookback_days),
            "items": items,
            "counts": counts,
            "slow_dead_stock_value_lkr": round(at_risk_value, 2),
            "confidence": round(confidence, 4),
            "model_name": "SMEGROW Inventory Movement Intelligence",
            "model_version": "1.0.1",
            "algorithm": "HYBRID_RULES_PLUS_KMEANS",
            "datetime_policy": "UTC_NORMALIZED",
        }
