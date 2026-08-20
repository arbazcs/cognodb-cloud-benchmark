import os
import gzip
import time
import requests
from neo4j import GraphDatabase
from dotenv import load_dotenv
from tqdm import tqdm

load_dotenv()

DATA_DIR = "./data"
DATA_FILE = os.path.join(DATA_DIR, "soc-pokec-relationships.txt.gz")
DATA_URL = os.getenv("DATASET_URL", "https://snap.stanford.edu/data/soc-pokec-relationships.txt.gz")
MAX_EDGES = int(os.getenv("MAX_RELATIONSHIPS", 100000))
BATCH_SIZE = 5000

def download_dataset():
    os.makedirs(DATA_DIR, exist_ok=True)
    if not os.path.exists(DATA_FILE):
        print(f"Downloading dataset from {DATA_URL}...")
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
        response = requests.get(DATA_URL, headers=headers, stream=True)
        response.raise_for_status()
        
        total_size = int(response.headers.get('content-length', 0))
        with open(DATA_FILE, 'wb') as file, tqdm(
            desc="Downloading",
            total=total_size,
            unit='iB',
            unit_scale=True,
            unit_divisor=1024,
        ) as bar:
            for data in response.iter_content(chunk_size=1024):
                size = file.write(data)
                bar.update(size)
        print("Download complete.")

def parse_edges(max_edges):
    edges = []
    print(f"Parsing top {max_edges} edges...")
    with gzip.open(DATA_FILE, 'rt', encoding='utf-8') as f:
        for line in f:
            if line.startswith('#') or not line.strip():
                continue
            parts = line.strip().split()
            if len(parts) >= 2:
                edges.append({"src": int(parts[0]), "dst": int(parts[1])})
                if len(edges) >= max_edges:
                    break
    return edges

def ingest_to_target(name, uri, user, password, edges):
    print(f"\n================ Loading {name} ================")
    auth = (user, password) if user and password else None
    driver = GraphDatabase.driver(uri, auth=auth)
    
    unique_nodes = set()
    for e in edges:
        unique_nodes.add(e["src"])
        unique_nodes.add(e["dst"])
        
    with driver.session() as session:
        try:
            session.run("CREATE CONSTRAINT FOR (u:User) REQUIRE u.id IS UNIQUE")
        except Exception:
            try:
                session.run("CREATE INDEX FOR (u:User) ON (u.id)")
            except Exception as e:
                print(f"Index note for {name}: {e}")

        query = """
        UNWIND $batch AS edge
        MERGE (a:User {id: edge.src})
        MERGE (b:User {id: edge.dst})
        MERGE (a)-[:FRIENDS]->(b)
        """
        
        start_time = time.perf_counter()
        for i in tqdm(range(0, len(edges), BATCH_SIZE), desc=f"Ingesting into {name}"):
            batch = edges[i:i + BATCH_SIZE]
            session.run(query, batch=batch)
        
        wall_clock = time.perf_counter() - start_time
        rel_per_sec = len(edges) / wall_clock
        nodes_per_sec = len(unique_nodes) / wall_clock
        
        print(f"[{name}] Done: {len(edges)} rels ({rel_per_sec:.2f} rel/s) in {wall_clock:.2f}s")
        
    driver.close()
    return {
        "Platform": name,
        "Nodes Ingested": len(unique_nodes),
        "Rels Ingested": len(edges),
        "Total Time (s)": round(wall_clock, 2),
        "Nodes/sec": round(nodes_per_sec, 2),
        "Rels/sec": round(rel_per_sec, 2)
    }
