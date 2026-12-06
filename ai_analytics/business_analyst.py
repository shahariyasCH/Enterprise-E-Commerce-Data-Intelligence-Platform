"""
AI-Powered Business Intelligence Analyst.

Retrieves verified aggregated metrics directly from the SQLite database,
detects real MoM trends and anomalies, and answers natural-language executive
questions using Gemini API or OpenAI API when configured, with a rich,
deterministic local analytical engine when running offline without API keys.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests
from dotenv import load_dotenv

from config import AI_CONFIG, PATHS
from database.sqlite_manager import SQLiteManager

logger = logging.getLogger(__name__)


class AIBusinessAnalyst:
    """Grounded AI & Deterministic Business Analyst backed by SQLite metrics."""

    def __init__(
        self,
        db_path: Optional[Path] = None,
        gemini_api_key: Optional[str] = None,
        openai_api_key: Optional[str] = None,
    ) -> None:
        self.db = SQLiteManager(db_path=db_path)
        self._explicit_gemini_key = gemini_api_key
        self._explicit_openai_key = openai_api_key

    def _resolve_keys(self) -> Dict[str, str]:
        """Reload .env dynamically so key edits take effect without server restart."""
        env_file = PATHS.base_dir / ".env"
        if env_file.exists():
            load_dotenv(env_file, override=True)
        return {
            "gemini_api_key": (
                self._explicit_gemini_key
                or os.getenv("GEMINI_API_KEY", "")
                or AI_CONFIG.gemini_api_key
            ).strip(),
            "gemini_model": os.getenv("GEMINI_MODEL", AI_CONFIG.gemini_model).strip(),
            "openai_api_key": (
                self._explicit_openai_key
                or os.getenv("OPENAI_API_KEY", "")
                or AI_CONFIG.openai_api_key
            ).strip(),
            "openai_model": os.getenv("OPENAI_MODEL", AI_CONFIG.openai_model).strip(),
        }

    def fetch_verified_context(self) -> Dict[str, Any]:
        """Query verified aggregated metrics directly from SQLite."""
        overall_df = self.db.query_df(
            """
            SELECT
                COUNT(DISTINCT order_id) AS total_orders,
                COUNT(DISTINCT customer_id) AS total_customers,
                SUM(quantity) AS total_units_sold,
                ROUND(SUM(revenue), 2) AS total_revenue,
                ROUND(SUM(total_cost), 2) AS total_cost,
                ROUND(SUM(profit), 2) AS total_profit,
                ROUND(SUM(discount), 2) AS total_discount,
                ROUND(AVG(revenue), 2) AS avg_order_value,
                ROUND(CASE WHEN SUM(revenue) > 0 THEN (SUM(profit) / SUM(revenue)) * 100.0 ELSE 0 END, 2) AS profit_margin_pct
            FROM sales_transactions;
            """
        )
        if overall_df.empty or overall_df.iloc[0]["total_orders"] == 0:
            return {"has_data": False}

        categories_df = self.db.query_df(
            """
            SELECT
                category,
                COUNT(DISTINCT order_id) AS orders,
                SUM(quantity) AS units_sold,
                ROUND(SUM(revenue), 2) AS revenue,
                ROUND(SUM(profit), 2) AS profit,
                ROUND(CASE WHEN SUM(revenue) > 0 THEN (SUM(profit) / SUM(revenue)) * 100.0 ELSE 0 END, 2) AS margin_pct
            FROM sales_transactions
            GROUP BY category
            ORDER BY profit DESC;
            """
        )

        regions_df = self.db.query_df(
            """
            SELECT
                region,
                COUNT(DISTINCT order_id) AS orders,
                ROUND(SUM(revenue), 2) AS revenue,
                ROUND(SUM(profit), 2) AS profit,
                ROUND(CASE WHEN SUM(revenue) > 0 THEN (SUM(profit) / SUM(revenue)) * 100.0 ELSE 0 END, 2) AS margin_pct
            FROM sales_transactions
            GROUP BY region
            ORDER BY revenue DESC;
            """
        )

        channels_df = self.db.query_df(
            """
            SELECT
                sales_channel,
                COUNT(DISTINCT order_id) AS orders,
                ROUND(SUM(revenue), 2) AS revenue,
                ROUND(SUM(profit), 2) AS profit
            FROM sales_transactions
            GROUP BY sales_channel
            ORDER BY revenue DESC;
            """
        )

        monthly_df = self.db.query_df(
            """
            SELECT
                year_month,
                COUNT(DISTINCT order_id) AS orders,
                ROUND(SUM(revenue), 2) AS revenue,
                ROUND(SUM(profit), 2) AS profit
            FROM sales_transactions
            GROUP BY year_month
            ORDER BY year_month ASC;
            """
        )

        products_df = self.db.query_df(
            """
            SELECT
                product_id,
                product_name,
                category,
                SUM(quantity) AS units_sold,
                ROUND(SUM(revenue), 2) AS revenue,
                ROUND(SUM(profit), 2) AS profit,
                ROUND(CASE WHEN SUM(revenue) > 0 THEN (SUM(profit) / SUM(revenue)) * 100.0 ELSE 0 END, 2) AS margin_pct
            FROM sales_transactions
            GROUP BY product_id, product_name, category
            ORDER BY revenue ASC;
            """
        )

        payment_df = self.db.query_df(
            """
            SELECT
                payment_status,
                COUNT(DISTINCT order_id) AS orders,
                ROUND(SUM(revenue), 2) AS revenue
            FROM sales_transactions
            GROUP BY payment_status
            ORDER BY orders DESC;
            """
        )

        # Detect MoM revenue anomalies (>15% drop or >25% spike)
        anomalies: List[Dict[str, Any]] = []
        if len(monthly_df) >= 2:
            monthly_df["prev_revenue"] = monthly_df["revenue"].shift(1)
            monthly_df["mom_pct"] = (
                (monthly_df["revenue"] - monthly_df["prev_revenue"])
                / monthly_df["prev_revenue"].replace(0, float("nan"))
            ) * 100.0
            for _, row in monthly_df.dropna(subset=["mom_pct"]).iterrows():
                pct = round(float(row["mom_pct"]), 2)
                if pct <= -15.0 or pct >= 25.0:
                    anomalies.append(
                        {
                            "year_month": row["year_month"],
                            "revenue": float(row["revenue"]),
                            "prev_revenue": float(row["prev_revenue"]),
                            "mom_change_pct": pct,
                            "type": "revenue_drop" if pct < 0 else "revenue_surge",
                        }
                    )

        return {
            "has_data": True,
            "overall": overall_df.iloc[0].to_dict(),
            "categories": categories_df.to_dict(orient="records"),
            "regions": regions_df.to_dict(orient="records"),
            "channels": channels_df.to_dict(orient="records"),
            "monthly_trends": monthly_df.drop(columns=["prev_revenue", "mom_pct"], errors="ignore").to_dict(orient="records"),
            "anomalies": anomalies,
            "low_performing_products": products_df.head(5).to_dict(orient="records"),
            "top_products": products_df.tail(5).iloc[::-1].to_dict(orient="records"),
            "payment_statuses": payment_df.to_dict(orient="records"),
        }

    def _call_gemini(
        self, question: str, context: Dict[str, Any], api_key: str, model: str
    ) -> Optional[str]:
        if not api_key:
            return None
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent?key={api_key}"
        )
        prompt = (
            "You are an Enterprise E-Commerce Business Intelligence Analyst.\n"
            "Answer the user's question concisely and insightfully using ONLY the verified "
            "database metrics below. Do NOT invent or extrapolate any numbers not present.\n\n"
            f"VERIFIED METRICS JSON:\n{json.dumps(context, indent=2)}\n\n"
            f"USER QUESTION: {question}"
        )
        try:
            resp = requests.post(
                url,
                json={"contents": [{"parts": [{"text": prompt}]}]},
                timeout=15,
            )
            resp.raise_for_status()
            data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            return str(text).strip()
        except Exception as exc:
            logger.warning("Gemini API call failed, falling back to local analyst: %s", exc)
            return None

    def _call_openai(
        self, question: str, context: Dict[str, Any], api_key: str, model: str
    ) -> Optional[str]:
        if not api_key:
            return None
        try:
            resp = requests.post(
                "https://api.openai.com/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": model,
                    "temperature": 0.2,
                    "messages": [
                        {
                            "role": "system",
                            "content": (
                                "You are an Enterprise E-Commerce BI Analyst. Use ONLY the verified "
                                "database metrics provided. Never invent financial metrics."
                            ),
                        },
                        {
                            "role": "user",
                            "content": f"Verified Metrics:\n{json.dumps(context)}\n\nQuestion: {question}",
                        },
                    ],
                },
                timeout=15,
            )
            resp.raise_for_status()
            data = resp.json()
            return str(data["choices"][0]["message"]["content"]).strip()
        except Exception as exc:
            logger.warning("OpenAI API call failed, falling back to local analyst: %s", exc)
            return None

    def _deterministic_answer(self, question: str, ctx: Dict[str, Any]) -> str:
        """Rule-based deterministic analyst grounded strictly in verified SQL metrics."""
        q = question.lower()
        ov = ctx["overall"]
        cats = ctx["categories"]
        regs = ctx["regions"]
        chans = ctx["channels"]
        monthly = ctx["monthly_trends"]
        anomalies = ctx["anomalies"]
        low_prods = ctx["low_performing_products"]
        top_prods = ctx["top_products"]

        top_cat = cats[0] if cats else {}
        low_cat = cats[-1] if cats else {}
        top_reg = regs[0] if regs else {}
        low_reg = regs[-1] if regs else {}
        top_chan = chans[0] if chans else {}

        # Specific question routing
        if "total revenue" in q or ("revenue" in q and "decrease" not in q and "drop" not in q and "trend" not in q):
            return (
                f"**Verified Financial Overview:**\n"
                f"- **Total Revenue:** ${ov['total_revenue']:,.2f} across **{ov['total_orders']:,}** orders "
                f"and **{ov['total_customers']:,}** customers\n"
                f"- **Total Profit:** ${ov['total_profit']:,.2f} (**{ov['profit_margin_pct']:.2f}%** profit margin)\n"
                f"- **Average Order Value (AOV):** ${ov['avg_order_value']:,.2f}\n"
                f"- **Total Discounts Granted:** ${ov['total_discount']:,.2f}"
            )

        if "category" in q or "most profit" in q:
            lines = [
                f"**Category Profitability Analysis:**",
                f"- **Top Profit Category:** **{top_cat.get('category')}** generating **${top_cat.get('profit', 0):,.2f}** profit "
                f"on **${top_cat.get('revenue', 0):,.2f}** revenue (**{top_cat.get('margin_pct', 0):.2f}%** margin).",
                f"- **Lowest Profit Category:** **{low_cat.get('category')}** with **${low_cat.get('profit', 0):,.2f}** profit "
                f"(**{low_cat.get('margin_pct', 0):.2f}%** margin).",
                "",
                "**All Categories Ranked by Profit:**",
            ]
            for c in cats:
                lines.append(
                    f"- {c['category']}: Revenue ${c['revenue']:,.2f} | Profit ${c['profit']:,.2f} | Margin {c['margin_pct']:.2f}% | Units {c['units_sold']:,}"
                )
            return "\n".join(lines)

        if "region" in q or "underperforming" in q:
            lines = [
                f"**Regional Performance Comparison:**",
                f"- **Leading Region:** **{top_reg.get('region')}** (${top_reg.get('revenue', 0):,.2f} revenue, "
                f"${top_reg.get('profit', 0):,.2f} profit, {top_reg.get('orders', 0):,} orders).",
                f"- **Lowest-Revenue Region:** **{low_reg.get('region')}** (${low_reg.get('revenue', 0):,.2f} revenue, "
                f"${low_reg.get('profit', 0):,.2f} profit, {low_reg.get('orders', 0):,} orders).",
                "",
                "**Recommendation:** Evaluate localized promotions, shipping lead times, and channel mix in "
                f"**{low_reg.get('region')}** to close the gap with **{top_reg.get('region')}**.",
            ]
            return "\n".join(lines)

        if "decrease" in q or "drop" in q or "anomal" in q:
            drops = [a for a in anomalies if a["type"] == "revenue_drop"]
            surges = [a for a in anomalies if a["type"] == "revenue_surge"]
            lines = ["**Monthly Revenue Anomaly & Dip Detection:**"]
            if drops:
                for d in drops[:5]:
                    lines.append(
                        f"- **Drop in {d['year_month']}:** Revenue fell **{d['mom_change_pct']:.2f}%** MoM "
                        f"(from ${d['prev_revenue']:,.2f} to ${d['revenue']:,.2f})."
                    )
            else:
                lines.append("- No severe month-over-month revenue drops (<= -15%) were detected in the dataset.")
            if surges:
                lines.append("")
                lines.append("**Notable Revenue Surges (>= +25% MoM):**")
                for s in surges[:3]:
                    lines.append(
                        f"- **{s['year_month']}:** +{s['mom_change_pct']:.2f}% MoM (${s['prev_revenue']:,.2f} -> ${s['revenue']:,.2f})."
                    )
            lines.append(
                "\n*Note:* Observed dips correspond to monthly order volume fluctuations and payment refund/failed rates "
                "captured in the transaction ledger."
            )
            return "\n".join(lines)

        if "trend" in q:
            if not monthly:
                return "No monthly trend data is available."
            best_m = max(monthly, key=lambda x: x["revenue"])
            worst_m = min(monthly, key=lambda x: x["revenue"])
            first_m, last_m = monthly[0], monthly[-1]
            return (
                f"**Sales Trend Summary ({first_m['year_month']} to {last_m['year_month']}):**\n"
                f"- **Peak Month:** **{best_m['year_month']}** (${best_m['revenue']:,.2f} revenue, ${best_m['profit']:,.2f} profit, {best_m['orders']} orders)\n"
                f"- **Lowest Month:** **{worst_m['year_month']}** (${worst_m['revenue']:,.2f} revenue, {worst_m['orders']} orders)\n"
                f"- **Detected Significant MoM Shifts:** {len(anomalies)} month(s) exceeded +/-15% / +25% MoM thresholds."
            )

        if "product" in q or "attention" in q:
            lines = ["**Products Requiring Attention (Lowest Revenue):**"]
            for p in low_prods:
                lines.append(
                    f"- **{p['product_name']}** ({p['category']}): ${p['revenue']:,.2f} revenue, "
                    f"${p['profit']:,.2f} profit ({p['margin_pct']:.2f}% margin), {p['units_sold']} units"
                )
            lines.append("\n**Top Performing Products for Comparison:**")
            for p in top_prods[:3]:
                lines.append(
                    f"- **{p['product_name']}** ({p['category']}): ${p['revenue']:,.2f} revenue, {p['units_sold']} units"
                )
            return "\n".join(lines)

        # Default executive summary + business recommendations
        return (
            f"**Executive Business Intelligence Summary:**\n"
            f"- **Overall Performance:** ${ov['total_revenue']:,.2f} total revenue, ${ov['total_profit']:,.2f} total profit "
            f"(**{ov['profit_margin_pct']:.2f}%** margin) across **{ov['total_orders']:,}** orders.\n"
            f"- **Top Profit Category:** **{top_cat.get('category')}** (${top_cat.get('profit', 0):,.2f} profit).\n"
            f"- **Strongest Region & Channel:** **{top_reg.get('region')}** (${top_reg.get('revenue', 0):,.2f}) and "
            f"**{top_chan.get('sales_channel')}** (${top_chan.get('revenue', 0):,.2f}).\n"
            f"- **Underperforming Segment:** **{low_reg.get('region')}** (${low_reg.get('revenue', 0):,.2f}) and "
            f"**{low_prods[0].get('product_name') if low_prods else 'N/A'}**.\n\n"
            f"**Data-Backed Recommendations:**\n"
            f"1. **Scale High-Margin Winners:** Increase inventory and ad spend on **{top_cat.get('category')}** "
            f"and **{top_prods[0].get('product_name') if top_prods else 'top SKUs'}**.\n"
            f"2. **Optimize Underperforming Region:** Run targeted bundles in **{low_reg.get('region')}**.\n"
            f"3. **Protect Margins on Discounts:** Review high-discount orders (${ov['total_discount']:,.2f} total discounts) "
            f"and low-velocity SKUs such as **{low_prods[0].get('product_name') if low_prods else 'tail products'}**."
        )

    def answer_question(self, question: str) -> Dict[str, Any]:
        """Answer a business question using live LLM (if configured) or local fallback."""
        ctx = self.fetch_verified_context()
        if not ctx.get("has_data"):
            return {
                "answer": "No sales data is loaded in SQLite yet. Run the ETL pipeline first.",
                "mode": "no_data",
                "verified_context": ctx,
            }

        keys = self._resolve_keys()
        gemini_ans = self._call_gemini(
            question, ctx, keys["gemini_api_key"], keys["gemini_model"]
        )
        if gemini_ans:
            return {"answer": gemini_ans, "mode": f"gemini ({keys['gemini_model']})", "verified_context": ctx}

        openai_ans = self._call_openai(
            question, ctx, keys["openai_api_key"], keys["openai_model"]
        )
        if openai_ans:
            return {"answer": openai_ans, "mode": f"openai ({keys['openai_model']})", "verified_context": ctx}

        return {
            "answer": self._deterministic_answer(question, ctx),
            "mode": "deterministic_local_analyst",
            "verified_context": ctx,
        }
