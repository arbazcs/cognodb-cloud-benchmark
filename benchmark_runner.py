import time
import numpy as np
from neo4j import GraphDatabase
from concurrent.futures import ThreadPoolExecutor

class GraphBenchmarkSuite:
    def __init__(self, name, uri, user, password):
        self.name = name
        auth = (user, password) if user and password else None
        self.driver = GraphDatabase.driver(uri, auth=auth)

    def _execute(self, query, params=None):
        start = time.perf_counter()
        with self.driver.session() as session:
            result = session.run(query, params or {})
            _ = list(result)
        return (time.perf_counter() - start) * 1000.0

    def run_workload_suite(self, sample_node_ids, iterations=100, warmup_runs=10):
        workloads = {
            "Point Lookup": "MATCH (u:User {id: $id}) RETURN u",
            "Indexed Lookup": "MATCH (u:User) WHERE u.id = $id RETURN u.id",
            "1-Hop Traversal": "MATCH (u:User {id: $id})-[:FRIENDS]->(f) RETURN count(f)",
            "2-Hop Traversal": "MATCH (u:User {id: $id})-[:FRIENDS*2]->(f) RETURN count(distinct f)",
            "3-Hop Traversal": "MATCH (u:User {id: $id})-[:FRIENDS*3]->(f) RETURN count(distinct f) LIMIT 300",
            "Aggregation (Degree)": "MATCH (u:User)-[r:FRIENDS]->() RETURN u.id, count(r) AS degree ORDER BY degree DESC LIMIT 10"
        }

        metrics = []
        for w_name, query in workloads.items():
            for w in range(warmup_runs):
                node_id = int(sample_node_ids[w % len(sample_node_ids)])
                params = {"id": node_id} if "$id" in query else {}
                try:
                    self._execute(query, params)
                except Exception:
                    pass

            latencies = []
            test_iters = iterations if "3-Hop" not in w_name else min(iterations, 30)
            for i in range(test_iters):
                node_id = int(sample_node_ids[(i + warmup_runs) % len(sample_node_ids)])
                params = {"id": node_id} if "$id" in query else {}
                try:
                    lat = self._execute(query, params)
                    latencies.append(lat)
                except Exception as e:
                    print(f"Error executing {w_name} on {self.name}: {e}")
                    break

            if latencies:
                metrics.append({
                    "Platform": self.name,
                    "Workload": w_name,
                    "p50 (ms)": round(float(np.percentile(latencies, 50)), 2),
                    "p95 (ms)": round(float(np.percentile(latencies, 95)), 2),
                    "Avg (ms)": round(float(np.mean(latencies)), 2),
                    "Runs": len(latencies)
                })
        return metrics

    def run_concurrent_mixed_workload(self, sample_node_ids, concurrency_levels=[1, 10, 40], total_ops=150):
        summary = []
        def worker(i):
            node_id = int(sample_node_ids[i % len(sample_node_ids)])
            if i % 5 == 0:
                q = "MERGE (a:User {id: $id}) MERGE (b:User {id: $new_id}) MERGE (a)-[:TEMP_INTERACT]->(b)"
                p = {"id": node_id, "new_id": node_id + 999999}
            else:
                q = "MATCH (u:User {id: $id})-[:FRIENDS]->(f) RETURN count(f)"
                p = {"id": node_id}
            return self._execute(q, p)

        for conc in concurrency_levels:
            start_wall = time.perf_counter()
            with ThreadPoolExecutor(max_workers=conc) as executor:
                latencies = list(executor.map(worker, range(total_ops)))
            
            duration = time.perf_counter() - start_wall
            summary.append({
                "Platform": self.name,
                "Concurrency": f"{conc} clients",
                "QPS (Mixed 80/20)": round(total_ops / duration, 2),
                "p50 (ms)": round(float(np.percentile(latencies, 50)), 2),
                "p95 (ms)": round(float(np.percentile(latencies, 95)), 2)
            })
        return summary

    def close(self):
        self.driver.close()
