"""Exercise the real transformations on a tiny synthetic staging export in isolation."""
import csv
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


def write(path, names, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(names.split())
        writer.writerows(rows)


class PipelineFixture(unittest.TestCase):
    def test_duplicate_conflict_and_repeat_buyer(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            src = Path(__file__).resolve().parents[1] / "pipelines"
            raw = root / "data/raw"
            model = root / "data/processed/model"
            scripts = root / "pipelines"
            scripts.mkdir()
            dims = ["mobile", "example", "organic", "Canada"]
            days = ["2020-11-15", "2020-12-02"]
            write(raw / "model/01_stg_sessions.csv",
                  "session_key user_key session_date device_category acquisition_source acquisition_medium country event_count page_views purchase_events new_user_session added_to_cart began_checkout purchased funnel_view funnel_cart funnel_checkout funnel_purchase",
                  [[f"s{i}", "visitor", day, *dims, 8, 1, count, 1-i, 1, 1, 1, 1, 1, 1, 1]
                   for i, (day,count) in enumerate(zip(days,[5,1]))])
            purchases = [("001",0,10,20),("001",0,11,20),("002",1,20,30),
                         ("003",0,12,5),("003",0,13,6),("",0,14,1)]
            write(raw / "model/02_stg_purchase_events.csv",
                  "transaction_id user_key session_key purchase_date purchase_timestamp_micros revenue_usd total_item_quantity device_category acquisition_source acquisition_medium country",
                  [[key,"visitor",f"s{i}",days[i],ts,rev,1,*dims] for key,i,ts,rev in purchases])
            events = [[days[i],"purchase",ts,key,"visitor",f"s{i}","payload",0,"SKU","Mug","Drinkware","Brand",1,rev,rev + (1 if i else -1)]
                      for key,i,ts,rev in purchases]
            events += [[days[0],event,t,"","visitor","s0","",0,"SKU","Mug","Home/Drinkware","Brand",1,20,""]
                       for event,t in [("view_item",1),("add_to_cart",2)]]
            write(raw / "product/01_stg_product_events.csv",
                  "event_date event_name event_timestamp transaction_id user_key session_key item_payload_key item_offset product_id product_name product_category product_brand quantity price_usd item_revenue_usd", events)
            for name in ["transform.py","transform_products.py","transform_customers.py","export_powerbi.py"]:
                shutil.copyfile(src / name, scripts / name)
                job = subprocess.run([sys.executable, str(scripts / name)], cwd=root,
                                     capture_output=True, text=True, env=dict(os.environ, PYTHONOPTIMIZE="0"))
                self.assertEqual(job.returncode, 0, job.stderr)
            def rows(name):
                with (model / (name + ".csv")).open() as stream:
                    return list(csv.DictReader(stream))
            self.assertEqual({r["transaction_id"] for r in rows("fact_purchases")}, {"001","002"})
            self.assertCountEqual([r["quality_status"] for r in rows("quarantined_purchase_events")],
                                  ["duplicate_transaction","conflicting_revenue","conflicting_revenue","missing_transaction_id"])
            self.assertEqual(len(rows("fact_purchase_items")), 2)
            summary = rows("category_summary")
            self.assertEqual(len(summary), 1)
            self.assertEqual(summary[0]["reporting_category"], "Drinkware")
            self.assertEqual(int(summary[0]["view_item_rows"]), 1)
            self.assertEqual(float(summary[0]["item_revenue_usd"]), 50)
            self.assertEqual(len(rows("dim_product")), 2)
            quality = {r["metric"]:float(r["value"]) for r in rows("product_quality_summary")}
            self.assertEqual(quality["matched_orders_with_differences"], 2)
            self.assertEqual(quality["sum_absolute_order_differences_usd"], 2)
            self.assertEqual(quality["item_minus_order_revenue_usd"], 0)
            self.assertEqual(float(rows("customer_summary")[0]["monetary_usd"]), 50)
            self.assertEqual(rows("customer_summary")[0]["customer_segment"], "Repeat purchaser")
            self.assertEqual(len(rows("customer_cohorts")), 2)
            self.assertTrue((model / "powerbi_semantic_model.xlsx").is_file())
