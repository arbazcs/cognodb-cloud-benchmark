import os
import pandas as pd
from tabulate import tabulate
from dotenv import load_dotenv
from load_data import download_dataset, parse_edges, ingest_to_target
from benchmark_runner import GraphBenchmarkSuite

load_dotenv()

TARGETS = [
    {"name": "CognoDB Cloud", "uri": os.getenv("COGNODB_URI"), "user": os.getenv("COGNODB_USER"), "pass": os.getenv("COGNODB_PASSWORD")},
    {"name": "Neo4j Aura Free", "uri": os.getenv("NEO4J_URI"), "user": os.getenv("NEO4J_USER"), "pass": os.getenv("NEO4J_PASSWORD")},
    {"name": "Memgraph Cloud", "uri": os.getenv("MEMGRAPH_URI"), "user": os.getenv("MEMGRAPH_USER"), "pass": os.getenv("MEMGRAPH_PASSWORD")},
    {"name": "FalkorDB Cloud", "uri": os.getenv("FALKORDB_URI"), "user": os.getenv("FALKORDB_USER"), "pass": os.getenv("FALKORDB_PASSWORD")},
    {"name": "Local Capped Baseline", "uri": os.getenv("LOCAL_BENCH_URI"), "user": os.getenv("LOCAL_BENCH_USER"), "pass": os.getenv("LOCAL_BENCH_PASSWORD")}
]

def main():
    download_dataset()
    edges = parse_edges(int(os.getenv("MAX_RELATIONSHIPS", 100000)))
    sample_nodes = list({e["src"] for e in edges[:500]})

    ingest_results = []
    workload_results = []
    concurrency_results = []

    for target in TARGETS:
        if not target["uri"] or "<" in target["uri"]:
            print(f"Skipping {target['name']}: Missing or incomplete configuration in .env")
            continue

        try:
            ing_res = ingest_to_target(target["name"], target["uri"], target["user"], target["pass"], edges)
            ingest_results.append(ing_res)

            bench = GraphBenchmarkSuite(target["name"], target["uri"], target["user"], target["pass"])
            w_res = bench.run_workload_suite(sample_nodes, iterations=100, warmup_runs=10)
            workload_results.extend(w_res)

            c_res = bench.run_concurrent_mixed_workload(sample_nodes, concurrency_levels=[1, 10, 40], total_ops=150)
            concurrency_results.extend(c_res)
            bench.close()
        except Exception as e:
            print(f"Failed to benchmark {target['name']}: {e}")

    print("\n" + "="*80)
    print("## 1. Data Ingestion Performance")
    if ingest_results:
        print(tabulate(pd.DataFrame(ingest_results), headers="keys", tablefmt="github"))

    print("\n## 2. Query Latency Breakdown (p50 / p95)")
    if workload_results:
        print(tabulate(pd.DataFrame(workload_results), headers="keys", tablefmt="github"))

    print("\n## 3. Mixed Concurrency Throughput (80% Read / 20% Write)")
    if concurrency_results:
        print(tabulate(pd.DataFrame(concurrency_results), headers="keys", tablefmt="github"))

if __name__ == "__main__":
    main()
