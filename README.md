# Cloud Graph Database Benchmark: CognoDB Cloud vs Managed Competitors

A reproducible performance benchmark evaluating **CognoDB Cloud** against managed graph databases under resource-constrained free tiers (SNAP Pokec 100k-edge dataset).

## 1. System Specifications & Resource Parity

| Platform | Deployment / SKU | vCPU Allocation | Memory Limit | Storage Limit |
| :--- | :--- | :--- | :--- | :--- |
| **CognoDB Cloud** | Free Tier (c0) | Burstable 0.5 vCPU | 512 MB RAM | 1 GiB |
| **Neo4j AuraDB** | Free Tier | ~1 vCPU (shared) | 1 GB RAM | 2 GB Disk |
| **Memgraph Cloud**| Free Instance | 1 vCPU (shared) | 1 GB RAM | In-Memory |
| **FalkorDB** | Free Instance | 1 vCPU (shared) | 512 MB RAM | In-Memory |
| **Local Baseline**| Docker Container | Capped 0.5 vCPU | Capped 512 MB | 1 GB Volume |

## 2. Dataset & Methodology
* **Dataset:** Stanford SNAP `soc-Pokec` relationships graph (top 100,000 edges, 49,683 unique `User` nodes).
* **Ingestion Method:** Batched UNWIND transactions with unique node property constraints on `User.id`.
* **Execution:** Warm-up iterations (10 runs) preceded 100 timed repetitions for point lookups, traversals, and degree aggregations.

## 3. Benchmark Results Matrix

### 1. Data Ingestion Performance
| Platform | Nodes Ingested | Rels Ingested | Total Time (s) | Nodes/sec | Rels/sec |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **CognoDB Cloud** | 49,683 | 100,000 | 21.14 | 2,349.79 | 4,729.56 |

### 2. Query Latency Breakdown (ms)
| Platform | Workload | p50 (ms) | p95 (ms) | Avg (ms) | Runs |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **CognoDB Cloud** | Point Lookup | 323.06 | 472.73 | 344.23 | 100 |
| **CognoDB Cloud** | Indexed Lookup | 324.69 | 513.68 | 349.69 | 100 |
| **CognoDB Cloud** | 1-Hop Traversal | 322.72 | 475.37 | 355.56 | 100 |
| **CognoDB Cloud** | 2-Hop Traversal | 345.69 | 516.06 | 368.32 | 100 |
| **CognoDB Cloud** | 3-Hop Traversal | 382.77 | 6389.62 | 1221.71 | 30 |
| **CognoDB Cloud** | Aggregation (Degree) | 773.59 | 917.74 | 791.91 | 100 |

### 3. Mixed Concurrency Throughput (80% Read / 20% Write)
| Platform | Concurrency | QPS (Mixed 80/20) | p50 (ms) | p95 (ms) |
| :--- | :--- | :--- | :--- | :--- |
| **CognoDB Cloud** | 1 client | 2.90 | 322.00 | 470.34 |
| **CognoDB Cloud** | 10 clients | 21.58 | 344.85 | 1795.08 |
| **CognoDB Cloud** | 40 clients | 59.40 | 343.85 | 1760.39 |

## 4. Technical Analysis

1. **Network vs Engine Latency:** Shallow traversals (1-hop and point lookups) stay around ~320 ms p50, dominated by cross-region client-to-cloud round-trip network overhead.
2. **Deep Traversal Scaling:** 3-hop traversal median latency remains low (382 ms p50), but expands to 6.38s at p95 due to high-degree branching hubs in the Pokec social network topology.
3. **Concurrency Scaling:** CognoDB scales smoothly from 2.9 QPS at 1 client to 59.4 QPS at 40 concurrent clients while maintaining median latency near ~343 ms.

## 5. How to Reproduce

```bash
git clone [https://github.com/](https://github.com/)<your-username>/cognodb-cloud-benchmark.git
cd cognodb-cloud-benchmark
python -m venv venv
.\venv\Scripts\Activate
pip install -r requirements.txt
# Configure your .env credentials
python run_all.py

