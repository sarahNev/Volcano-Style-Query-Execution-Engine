# Volcano-Style Query Execution Engine

A from-scratch implementation of the Volcano iterator model for query execution, built in Python. Parses JSON query plans, constructs operator pipelines, and outputs results to CSV. With query optimization via predicate and projection pushdown.

## Architecture

The system is built around an abstract `Operator` base class with three methods: `open()`, `next()`, and `close()`. Six operators are implemented as subclasses:

| Operator | Description |
|----------|-------------|
| `Scan` | Reads rows from a CSV file |
| `Select` | Filters rows by predicate |
| `Project` | Evaluates expressions and selects columns |
| `Join` | Nested-loop join across two inputs |
| `HashJoin` | Hash-based join for improved performance |
| `Limit` | Caps the number of output rows |

The `build()` function parses a JSON query plan and recursively constructs the operator tree. Each operator calls `next()` on its child to pull rows through the pipeline.

## Query Optimizations

Two query plan optimizations are implemented on top of the core engine:

**Projection Pushdown** — Before execution, the system analyzes which columns each operator actually needs and pushes those requirements down to the `Scan` operator. This reduces the number of columns read and passed through the pipeline, lowering memory overhead.

**Predicate Pushdown** — Filter conditions are moved as early in the query plan as possible (into the `Scan` operator when applicable), eliminating rows before they propagate upstream. This is the most impactful optimization, as shown in benchmarks.

## Benchmarks

All benchmarks compare against [DuckDB](https://duckdb.org/) and are averaged over 5 runs.

**Hash Join vs. Nested-Loop Join** (10,000-row coffee dataset, self-join):
- Normal join: ~5.5 seconds
- Hash join: ~0.1 seconds — roughly **55× faster**

**Predicate Pushdown** reduces query 3 runtime from ~125 seconds to ~8 seconds on the large dataset. Projection pushdown provides a smaller but consistent improvement (~5%). On smaller queries, projection pushdown can add overhead due to the pre-execution analysis cost.

## File Structure

```
├── Operator_Linked.py     # Core Volcano engine (all operators + optimizations)
├── True_SQL_Linked.py     # DuckDB reference implementation for validation
├── Linked.py              # Test harness: runs both engines, times and compares output
└── examples/
    ├── example2/          # Small dataset for basic functionality testing
    └── example3/          # Large dataset (10,000 rows) for benchmark queries
        ├── synthetic_coffee_health_10000.csv
        └── Country_data.csv
```

## How to Run

### Prerequisites
```bash
pip install duckdb pandas
```

### Running a Query

Call the `run()` function in `Operator_Linked.py` directly:

```python
from Operator_Linked import run

query = {
    "operator": "Project",
    "exprs": [{"col": "name"}, {"col": "total"}],
    "input": {
        "operator": "Select",
        "predicate": {"op": "GT", "left": {"col": "total"}, "right": {"const": 200.0, "type": "float"}},
        "input": {
            "operator": "Scan",
            "filepath": "examples/example3/synthetic_coffee_health_10000.csv"
        }
    }
}

run(query, filepath="examples/example3/", output_filepath="output/result.csv")
```

### Running the Full Benchmark Suite

Edit `Linked.py` to point to your dataset directories, then:

```bash
python Linked.py
```

This runs all queries on both the Volcano engine and DuckDB, compares results, and prints timing.

## Design Decisions

**Isolated operator state** — Each operator owns its own columns, predicates, and inputs. This keeps operators self-contained and easy to extend, at the cost of making global optimizations harder (which is why pushdown required a separate pre-execution pass).

**`link_op` for predicate pushdown** — To remove unnecessary `Select` operators, each operator tracks its parent via a `parent` variable set by `link_op()` after the tree is built. This adds overhead but keeps pushdown modular and avoids coupling it to the core parsing logic.

**DuckDB for validation** — Every query runs on both engines and outputs are compared. This made it easy to catch correctness bugs as new features were added.
