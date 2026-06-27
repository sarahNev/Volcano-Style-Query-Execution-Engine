
#import Operator_Linked 
import os

from Operator_Linked import run as run_m
from True_SQL_Linked import run as run_t
import pandas as pd
import time

def queries_run(filepath,output_filepath,json_queries,queries,tables,output_file_starting_number,pushdown_projection=False,pushdown_predicate=False):
    time_list_V = []
    time_list_S = []
    for json_str,query in zip(json_queries, queries):

        outputfileV = output_filepath+"_V"+str(output_file_starting_number)+".csv"
        outputfileS = output_filepath+"_S"+str(output_file_starting_number)+".csv"

        #run volcano
        start = time.time()
        run_m(json_str,filepath,outputfileV,pushdown_projection,pushdown_predicate)
        end = time.time()      
        elapsed = end - start
        time_list_V.append(elapsed)
        print(f"Volcano implementation SQL done. Time taken: {elapsed:.5f} seconds")


        ### Use a modern query method
        ### need to change varables "query" and change "files" when running something else
        start = time.time()
        run_t(query,filepath,outputfileS,tables)
        end = time.time()      
        elapsed = end - start
        time_list_S.append(elapsed)
        print(f"Modern SQL done. Time taken: {elapsed:.5f} seconds")

        #print where files where written too
        print(f"Results written to {outputfileV} and {outputfileS}")

        ### this compares if the files are equal
        equal = pd.read_csv(outputfileV).equals(pd.read_csv(outputfileS))
        print("Files are equal?", equal)
        output_file_starting_number = output_file_starting_number+1
    return output_file_starting_number,time_list_V,time_list_S
        



if __name__ == "__main__":


    ### query_open_high_value_orders.json
    json_str1 = '''
    {
    "op": "Limit",
    "limit": 10,
    "input": {
        "op": "Project",
        "exprs": [
        { "as": "order_id", "expr": { "col": "o.order_id" } },
        { "as": "customer_id", "expr": { "col": "o.customer_id" } },
        { "as": "total", "expr": { "col": "o.total" } }
        ],
        "input": {
        "op": "Select",
        "predicate": {
            "op": "GT",
            "left": { "col": "o.total" },
            "right": { "const": 200.0, "type": "float" }
        },
        "input": {
            "op": "Select",
            "predicate": {
            "op": "EQ",
            "left": { "col": "o.status" },
            "right": { "const": "OPEN", "type": "string" }
            },
            "input": {
            "op": "Scan",
            "table": "orders.csv",
            "as": "o"
            }
        }
        }
    }
    }
    '''
    
    ### query_recent_usa_discount.json
    json_str2 = '''
    {
    "op": "Project",
    "exprs": [
        { "as": "order_id", "expr": { "col": "o.order_id" } },
        { "as": "country", "expr": { "col": "o.country" } },
        { "as": "discounted_total", "expr": {
            "op": "MUL",
            "left": { "col": "o.total" },
            "right": { "const": 0.9, "type": "float" }
        } }
    ],
    "input": {
        "op": "Select",
        "predicate": {
        "op": "EQ",
        "left": { "col": "o.order_year" },
        "right": { "const": 2024, "type": "int" }
        },
        "input": {
        "op": "Select",
        "predicate": {
            "op": "EQ",
            "left": { "col": "o.country" },
            "right": { "const": "USA", "type": "string" }
        },
        "input": {
            "op": "Scan",
            "table": "orders.csv",
            "as": "o"
        }
        }
    }
    }

    '''

    ### query_open_order_line_totals.json
    json_str3 = '''
    {
    "op": "Project",
    "exprs": [
        { "as": "order_id", "expr": { "col": "o.order_id" } },
        { "as": "sku", "expr": { "col": "i.sku" } },
        { "as": "line_total", "expr": {
            "op": "MUL",
            "left": { "col": "i.quantity" },
            "right": { "col": "i.unit_price" }
        } }
    ],
    "input": {
        "op": "Select",
        "predicate": {
        "op": "EQ",
        "left": { "col": "o.status" },
        "right": { "const": "OPEN", "type": "string" }
        },
        "input": {
        "op": "Join",
        "condition": {
            "op": "EQ",
            "left": { "col": "o.order_id" },
            "right": { "col": "i.order_id" }
        },
        "left": {
            "op": "Scan",
            "table": "orders.csv",
            "as": "o"
        },
        "right": {
            "op": "Scan",
            "table": "order_items.csv",
            "as": "i"
        }
        }
    }
    }

    '''

    json_str4 = '''{
  "op": "Project",
  "exprs": [
    { "as": "order_id", "expr": { "col": "o.order_id" } }
    ],
    "input": {
        "op": "Scan",
        "table": "orders.csv",
        "as": "o"
    }
    }'''


    ### query_open_high_value_orders sql
    query1 = """
        SELECT o.order_id,
            o.customer_id,
            o.total
        FROM orders AS o
        WHERE o.status = 'OPEN'
        AND o.total > 200.0
        LIMIT 10;
    """

    ### query_recent_usa_discount sql
    query2 = """ 
    SELECT o.order_id,
        o.country,
        o.total * 0.9 AS discounted_total
    FROM orders AS o
    WHERE o.country = 'USA'
    AND o.order_year = 2024;
    """

    ### query_open_order_line_totals sql
    query3= """
    SELECT o.order_id,
        i.sku,
        i.quantity * i.unit_price AS line_total
    FROM orders AS o
    JOIN order_items AS i
    ON o.order_id = i.order_id
    WHERE o.status = 'OPEN';
    """

    query4 = """
    SELECT o.order_id AS order_id
    FROM orders AS o;
    """


    ########## change variables here or make new function call
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

    FILEPATH = os.path.join(BASE_DIR, "examples", "example2") + os.sep
    OUTPUT_FILEPATH = os.path.join(BASE_DIR, "Output", "Output_Example2", "output")
    
    json_strs = [json_str1,json_str2,json_str3,json_str4]
    querys = [query1,query2,query3,query4]
    output_file_number = 1
    tables = ["orders.csv","order_items.csv"]
    output_file_number,time_list_v,time_list_S = queries_run(FILEPATH,OUTPUT_FILEPATH,json_strs,querys,tables,output_file_number,True,True)
    print(time_list_v)
    print(time_list_S)
    ########## using another table 


#testing projection and predicate pushdown with a big query
    json_str1 = '''
{
  "op": "Limit",
  "limit": 5,
  "input": {
    "op": "Project",
    "exprs": [
      { "as": "ID", "expr": { "col": "t.ID" } },
      { "as": "Age", "expr": { "col": "t.Age" } },
      { "as": "BMI", "expr": { "col": "t.BMI" } }
    ],
    "input": {
      "op": "Select",
      "predicate": {
        "op": "LT",
        "left": { "col": "t.Sleep_Hours" },
        "right": { "const": 6.0, "type": "float" }
      },
      "input": {
        "op": "Select",
        "predicate": {
          "op": "EQ",
          "left": { "col": "t.Smoking" },
          "right": { "const": 0, "type": "int" }
        },
        "input": {
          "op": "Select",
          "predicate": {
            "op": "GT",
            "left": { "col": "t.Age" },
            "right": { "const": 30, "type": "int" }
          },
          "input": {
            "op": "Select",
            "predicate": {
              "op": "EQ",
              "left": { "col": "t.Country" },
              "right": { "const": "UK", "type": "string" }
            },
            "input": {
              "op": "Scan",
              "table": "synthetic_coffee_health_10000.csv",
              "as": "t"
            }
          }
        }
      }
    }
  }
}
'''


# testing predicate push down without join
    json_str2 = '''
    {
      "op": "Project",
      "exprs": [
        { "as": "ID", "expr": { "col": "t.ID" } },
        { "as": "Age", "expr": { "col": "t.Age" } },
        { "as": "Sleep_Quality", "expr": { "col": "t.Sleep_Quality" } },
        { "as": "Coffee_Intake", "expr": { "col": "t.Coffee_Intake" } }
      ],
      "input": {
        "op": "Select",
        "predicate": {
          "op": "GT",
          "left": { "col": "t.Coffee_Intake" },
          "right": { "const": 1.5, "type": "float" }
        },
        "input": {
          "op": "Select",
          "predicate": {
            "op": "LT",
            "left": { "col": "t.BMI" },
            "right": { "const": 25.0, "type": "float" }
          },
          "input": {
            "op": "Select",
            "predicate": {
              "op": "AND",
              "left": {
                "op": "EQ",
                "left": { "col": "t.Country" },
                "right": { "const": "Canada", "type": "string" }
              },
              "right": {
                "op": "EQ",
                "left": { "col": "t.Sleep_Quality" },
                "right": { "const": "Excellent", "type": "string" }
              }
            },
            "input": {
              "op": "Scan",
              "table": "synthetic_coffee_health_10000.csv",
              "as": "t"
            }
          }
        }
      }
    }
    '''

# testing predicate pushdown with join
    json_str3 = '''
{
  "op": "Project",
  "exprs": [
    { "as": "ID", "expr": { "col": "t.ID" } },
    { "as": "Stress_Level", "expr": { "col": "t.Stress_Level" } }
  ],
  "input": {
    "op": "Select",
    "predicate": {
      "op": "EQ",
      "left": { "col": "t.Country" },
      "right": { "const": "USA", "type": "string" }
    },
    "input": {
      "op": "Join",
      "condition": {
        "op": "EQ",
        "left": { "col": "t.ID" },
        "right": { "col": "u.ID" }
      },
      "left": {
        "op": "Scan",
        "table": "synthetic_coffee_health_10000.csv",
        "as": "t"
      },
      "right": {
        "op": "Scan",
        "table": "synthetic_coffee_health_10000.csv",
        "as": "u"
      }
    }
  }
}
'''

# tests hash join compared to query 3   
    json_str4 = '''
{
  "op": "Project",
  "exprs": [
    { "as": "ID", "expr": { "col": "t.ID" } },
    { "as": "Stress_Level", "expr": { "col": "t.Stress_Level" } }
  ],
  "input": {
    "op": "Select",
    "predicate": {
      "op": "EQ",
      "left": { "col": "t.Country" },
      "right": { "const": "USA", "type": "string" }
    },
    "input": {
      "op": "Join",
      "method": "hash",
      "condition": {
        "op": "EQ",
        "left": { "col": "t.ID" },
        "right": { "col": "u.ID" }
      },
      "left": {
        "op": "Scan",
        "table": "synthetic_coffee_health_10000.csv",
        "as": "t"
      },
      "right": {
        "op": "Scan",
        "table": "synthetic_coffee_health_10000.csv",
        "as": "u"
      }
    }
  }
}
'''

# tests hash join on two data sets  part 1
    json_str5 = '''
  {
  "op": "Project",
  "exprs": [
    { "as": "ID", "expr": { "col": "t.ID" } },
    { "as": "Country", "expr": { "col": "t.Country" } },
    { "as": "health", "expr": { "col": "c.health" } }
  ],
  "input": {
    "op": "Join",
    "method": "auto",
    "condition": {
      "op": "EQ",
      "left": { "col": "t.Country" },
      "right": { "col": "c.country" }
    },
    "left": {
      "op": "Select",
      "predicate": {
        "op": "EQ",
        "left": { "col": "t.Sleep_Quality" },
        "right": { "const": "Good", "type": "string" }
      },
      "input": {
        "op": "Scan",
        "table": "synthetic_coffee_health_10000.csv",
        "as": "t"
      }
    },
    "right": {
      "op": "Scan",
      "table": "Country_data.csv",
      "as": "c"
    }
  }
}
'''
    
  # tests hash join on two data sets  part 2
    json_str6 = '''
  {
  "op": "Project",
  "exprs": [
    { "as": "ID", "expr": { "col": "t.ID" } },
    { "as": "Country", "expr": { "col": "t.Country" } },
    { "as": "health", "expr": { "col": "c.health" } }
  ],
  "input": {
    "op": "Join",
    "method": "hash",
    "condition": {
      "op": "EQ",
      "left": { "col": "t.Country" },
      "right": { "col": "c.country" }
    },
    "left": {
      "op": "Select",
      "predicate": {
        "op": "EQ",
        "left": { "col": "t.Sleep_Quality" },
        "right": { "const": "Good", "type": "string" }
      },
      "input": {
        "op": "Scan",
        "table": "synthetic_coffee_health_10000.csv",
        "as": "t"
      }
    },
    "right": {
      "op": "Scan",
      "table": "Country_data.csv",
      "as": "c"
    }
  }
}
'''
    
    query1 = """
    SELECT ID, Age, BMI
    FROM synthetic_coffee_health_10000
    WHERE Country = 'UK'
    AND Age > 30
    AND Smoking = 0
    AND Sleep_Hours < 6
    LIMIT 5;
    """

    query2 = """
    SELECT ID, Age, Sleep_Quality, Coffee_Intake
    FROM synthetic_coffee_health_10000
    WHERE Country = 'Canada'
      AND Sleep_Quality = 'Excellent'
      AND BMI < 25
      AND Coffee_Intake > 1.5;
    """

    query3 = """
    SELECT t.ID, t.Stress_Level
    FROM synthetic_coffee_health_10000 AS t
    JOIN synthetic_coffee_health_10000 AS u
    ON t.ID = u.ID
    WHERE t.Country = 'USA';
    """
 
    query4 = """
    SELECT t.ID, t.Stress_Level
    FROM synthetic_coffee_health_10000 AS t
    JOIN synthetic_coffee_health_10000 AS u
    ON t.ID = u.ID
    WHERE t.Country = 'USA';
    """

    query5 = """
    SELECT t.ID, t.country, c.health as health
    FROM synthetic_coffee_health_10000 t
    JOIN Country_data c
      ON t.Country = c.country
    WHERE t.Sleep_Quality = 'Good';
    """

    query6 = """
    SELECT t.ID, t.country, c.health as health
    FROM synthetic_coffee_health_10000 t
    JOIN Country_data c
      ON t.Country = c.country
    WHERE t.Sleep_Quality = 'Good';
    """

    FILEPATH = os.path.join(BASE_DIR, "examples", "example3") + os.sep
    OUTPUT_FILEPATH = os.path.join(BASE_DIR, "Output", "Output_Example3", "output")
    
    json_strs = [json_str1,json_str2,json_str3,json_str4,json_str5,json_str6]
    querys = [query1,query2,query3,query4,query5,query6]
    tables = ["synthetic_coffee_health_10000.csv","Country_data.csv"]
    output_file_number = 1
    output_file_number,time_list_v1,time_list_S1 = queries_run(FILEPATH,OUTPUT_FILEPATH,json_strs,querys,tables,output_file_number,True,True)
    output_file_number,time_list_v2,time_list_S2 = queries_run(FILEPATH,OUTPUT_FILEPATH,json_strs,querys,tables,output_file_number,False,True)
    output_file_number,time_list_v3,time_list_S3 = queries_run(FILEPATH,OUTPUT_FILEPATH,json_strs,querys,tables,output_file_number,True,False)
    output_file_number,time_list_v4,time_list_S4 = queries_run(FILEPATH,OUTPUT_FILEPATH,json_strs,querys,tables,output_file_number,False,False)


    print("________________Projection: True, Predicate:True___________________")
    print(time_list_v1)
    print("________________Projection: False, Predicate:True___________________")
    print(time_list_v2)
    print("________________Projection: True, Predicate:False___________________")
    print(time_list_v3)
    print("________________Projection: False, Predicate:False___________________")
    print(time_list_v4)