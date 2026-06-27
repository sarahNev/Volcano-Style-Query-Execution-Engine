import csv
import json
import os

plan_start = None

class Operator:

    def open(self):
        raise NotImplementedError
    def next(self):
        raise NotImplementedError
    def close(self):
        raise NotImplementedError

class Scan(Operator): 
    def __init__(self,file,schema,alias,required_columns=None,row_requirments=None):
        self.file = file
        self.schema = schema
        self.alias = alias 
        self.table = None
        self.parent = None
        self.required_columns = None
        self.row_requirments = None

    def open(self):
        self.table = open(self.file,newline="")
        self.reader = csv.reader(self.table)
        # skip header row
        next(self.reader)
        
    def next(self):
        try:
            while(True):
                row = next(self.reader) # get the row 
                
                result_row = {}
                for val, col in zip(row, self.schema["columns"]):
                    col_key = f"{self.alias}.{col['name']}"
                    if self.required_columns is None or col_key in self.required_columns:
                        result_row[col_key] = (val, col["type"])

                if self.row_requirments is not None and self.row_requirments != [] :
                    result_all = True
                    for x in self.row_requirments:
                        
                        ### assuming x is a list of lists
                        result = eval_expr({
                            "op": x[0],
                            "left": x[1],
                            "right": x[2]
                        }, result_row)

                        if result == False:
                            result_all = False
                            break  
                    if result_all:
                        return result_row
                    else:
                        continue
                else:

                    return result_row
        except StopIteration:
            return None

    def close(self):
        if self.table:
            self.table.close

class Select(Operator):
    def __init__(self,input,predicate_op,predicate_left,predicate_right):
        self.input = input
        # for select statements
        self.op = predicate_op              
        self.left = predicate_left        
        self.right = predicate_right
        self.parent = None

    def open(self):
        self.input.open()
        
    def next(self):

        try:
            while(True):
                row = self.input.next() # get the row 
                if row is None: # if nothing left return None
                    return None
                
                #row_value = cast_value(row[self.left["col"]][1],row[self.left["col"]][0])
                #compar_value = cast_value(self.right["type"],(self.right["const"]))
                result = eval_expr({
                    "op": self.op,
                    "left": self.left,
                    "right": self.right
                }, row)

                if(result == True):
                    return row
        
        except StopIteration:
            return None
        
    def close(self):
        self.input.close()

class Limit(Operator):
    def __init__(self,input,limit):
        self.input = input
        self.limit = limit
        
        self.int = 0
        self.parent = None

    def open(self):
        self.input.open()

    def next(self):
        while(self.limit == None or self.int < self.limit):
            row = self.input.next() # get the row 
            if row is None: # if nothing left return None
                return None
            self.int = self.int +1
            return row
        return None
       
            
        
    def close(self):
        self.input.close()

class Join(Operator):
    def __init__(self,input1,key1,input2,key2,op):
        # for first file
        
        self.input1 = input1
        self.key1 = key1
        self.row1 = None
        # for second file
        self.key2 = key2
        self.input2 = input2
        self.right_buffer = []
        self.right_index = 0

        self.op = op
        self.parent = None
    def open(self):
        self.input1.open()
        self.input2.open()
        self.row1 = self.input1.next()
        self.right_buffer = []
        while True: # chatgpt
            r = self.input2.next()
            if r is None:
                break
            self.right_buffer.append(r)
        self.right_index = 0

    def next(self):
         # get the row 
        while(self.row1 is not None):
            
            while(self.right_index < len(self.right_buffer)):
                row2 = self.right_buffer[self.right_index]
                self.right_index = self.right_index + 1
                
                merged_row = {**self.row1, **row2}

                result = eval_expr({
                    "op": self.op,
                    "left": self.key1,
                    "right": self.key2
                }, merged_row)

                if(result):
                    return merged_row
            
            self.row1 = self.input1.next()
            self.right_index = 0
        return None
                    
    def close(self):
      self.input1.close()
      self.input2.close()

class HashJoin(Operator):
    def __init__(self, input1, key1, input2, key2, op):
        """
        Hash join implementation.
        Builds hash table from input2 (right side), probes with input1 (left side).
        
        Args:
            input1: Left input operator
            key1: Left join key (field name or expression)
            input2: Right input operator  
            key2: Right join key (field name or expression)
            op: Join condition operator (e.g., "=", "<", etc.)
        """
        self.input1 = input1
        self.key1 = key1
        self.input2 = input2
        self.key2 = key2
        self.op = op
        self.parent = None
        
        # Hash table: maps key values to lists of matching rows
        self.hash_table = {}
        
        # Current state for iteration
        self.current_left_row = None
        self.current_matches = []
        self.match_index = 0
    
    def open(self):
        """Build hash table from right input, prepare left input for probing."""
        self.input1.open()
        self.input2.open()
        
        # Build phase: create hash table from right input
        self.hash_table = {}
        while True:
            right_row = self.input2.next()
            if right_row is None:
                break
            
            # Extract the join key value from the right row
            key_value = self._extract_key(right_row, self.key2)
            
            # Add row to hash table (handle collisions with list)
            if key_value not in self.hash_table:
                self.hash_table[key_value] = []
            self.hash_table[key_value].append(right_row)
        
        # Prepare for probe phase
        self.current_left_row = None
        self.current_matches = []
        self.match_index = 0
    
    def next(self):
        """Probe hash table with left input rows."""
        while True:
            # Step 1: Check if we have pending matches from the current left row
            if self.match_index < len(self.current_matches):
                # We have a match to return
                right_row = self.current_matches[self.match_index]
                self.match_index += 1
                
                # Merge the left and right rows
                merged_row = {**self.current_left_row, **right_row}
                
                # Verify the join condition is satisfied
                if self._check_join_condition(merged_row):
                    return merged_row
                # If condition fails, continue to next match
                continue
            
            # Step 2: No more pending matches, so fetch the next left row
            # (On first call, current_left_row is None, so this fetches row 1)
            # (On subsequent calls, this fetches row 2, 3, 4, etc.)
            self.current_left_row = self.input1.next()
            
            # Step 3: Check if we've exhausted the left input
            if self.current_left_row is None:
                return None  # No more rows to join
            
            # Step 4: Probe the hash table with the new left row's key
            left_key_value = self._extract_key(self.current_left_row, self.key1)
            
            # Step 5: Get all right rows that match this key (empty list if no matches)
            self.current_matches = self.hash_table.get(left_key_value, [])
            self.match_index = 0
            
            # Loop continues: if there are matches, Step 1 will return them
            # If no matches, we'll go back to Step 2 and fetch the next left row
    
    def close(self):
        """Clean up resources."""
        self.input1.close()
        self.input2.close()
        self.hash_table = {}
    
    def _extract_key(self, row, key_expr):
        """
        Extract key value from a row.
        
        Args:
            row: The data row
            key_expr: Key expression (field name or dict expression)
        
        Returns:
            The key value (made hashable if needed)
        """
        if isinstance(key_expr, dict):
            # It's an expression, evaluate it
            value = eval_expr(key_expr, row)
        else:
            # It's a simple field name
            value = row.get(key_expr)
        
        # Make value hashable (convert lists to tuples, etc.)
        return self._make_hashable(value)
    
    def _make_hashable(self, value):
        """Convert value to hashable type."""
        if isinstance(value, list):
            return tuple(value)
        elif isinstance(value, dict):
            return tuple(sorted(value.items()))
        return value
    
    def _check_join_condition(self, merged_row):
        """Evaluate the full join condition on merged row."""
        result = eval_expr({
            "op": self.op,
            "left": self.key1,
            "right": self.key2
        }, merged_row)
        return result
    
class Project(Operator):
    def __init__(self,input,exprs):
        self.input = input
        self.exprs = exprs
        self.parent = None
    def open(self):
        self.input.open()

    def next(self):
        row = self.input.next()
        if row is None: # if nothing left return None
            return None
        row_new = {}
        for ex in self.exprs:
            alias = ex["as"]
            expr = ex["expr"]

            if(len(expr)==1):
                row_new[alias] = (row[expr["col"]])

            else:
                row_new[alias] = (eval_expr(expr,row))
        return row_new
    
    def close(self):
        self.input.close()
    


type_map = { # thanks chatgpt # needed to use dynamic type casting 
                    "int": int,
                    "float": float,
                    "str": str,
                    "string": str,   # sometimes JSON uses "string"
                    "bool": bool
                }

def cast_value(typ, value): # needed because bool's are weird to type caset when strings
    if typ == "bool":
        return str(value).lower() in ("true")
    return type_map[typ](value)

def eval_expr(expr, row): ### partially thanks to chat gpt
    """
    Recursively evaluate an expression tree against a row (dict).
    - expr: dict like {"op": "MUL", "left": {...}, "right": {...}}
    - row:  dict mapping column names ("o.total") -> values
    """

    # Case 1: constant
    if "const" in expr:
       return cast_value(expr["type"], expr["const"])

    # Case 2: column reference
    if "col" in expr:
        table_col = expr["col"]  # e.g. "o.total"
        value, col_type = row[table_col]  # row stores ("40.00", "float")
        return cast_value(col_type, value)

    # Case 3: operator
    if "op" in expr: 
        op = expr["op"]

        # Unary operator (e.g., NOT)
        if op == "NOT":
            return not eval_expr(expr["input"], row)
        ### need to do add and or
       
        # Binary operators
        left = eval_expr(expr["left"], row)
        right = eval_expr(expr["right"], row)
    
        if op == "ADD":
            return left + right
        elif op == "SUB":
            return left - right
        elif op == "MUL":
            return left * right
        elif op == "DIV":
            return left / right
        elif op == "MOD":
            return left % right
        elif op == "GT":
            return left > right
        elif op == "LT":
            return left < right
        elif op == "EQ":
            return left == right
        elif op == "NEQ":
            return left != right
        elif op == "AND":
            return left and right
        elif op == "OR":
            return left or right
        else:
            raise ValueError(f"Unknown operator: {op}")

    raise ValueError(f"Invalid expression: {expr}")

def build(json_dict,FILEPATH):

    #"op": "Join", "method": "auto"
    op = json_dict["op"]

    if op == "Scan":
        file_json = json_dict["table"]
        file_path = FILEPATH + file_json

        base, _ = os.path.splitext(file_json)  
        schema_file = base + ".schema.json"
        schema = os.path.join(FILEPATH,  schema_file)
        with open(schema) as t:
         schema = json.load(t)

        alias = json_dict["as"]
        return(Scan(file=file_path,schema=schema,alias=alias))  

    elif op == "Select":
        predicate_op  = json_dict["predicate"]["op"]
        predicate_left = json_dict["predicate"]["left"]
        predicate_right = json_dict["predicate"]["right"]
        return(Select(input=build(json_dict["input"],FILEPATH),predicate_op=predicate_op,predicate_left=predicate_left,predicate_right=predicate_right))
        
    elif op == "Limit":
        limit_str = json_dict["limit"]
        if limit_str != "unb":
            limit = int(limit_str)  
        else:
            limit = None      # need to handle this
        return(Limit(input=build(json_dict["input"],FILEPATH),limit=limit))
    
    elif op == "Join":
        if 'method' not in json_dict or json_dict['method'] == 'auto':
            key1 = json_dict["condition"]["left"] # was kinda confused if this could be nested
            key2 = json_dict["condition"]["right"]
            op = json_dict["condition"]["op"]
            return(Join(input1=build(json_dict["left"],FILEPATH),key1=key1,input2=build(json_dict["right"],FILEPATH),key2=key2,op=op))
        elif json_dict['method']== 'hash':
            key1 = json_dict["condition"]["left"] # was kinda confused if this could be nested
            key2 = json_dict["condition"]["right"]
            op = json_dict["condition"]["op"]
            return(HashJoin(input1=build(json_dict["left"],FILEPATH),key1=key1,input2=build(json_dict["right"],FILEPATH),key2=key2,op=op))
        else:
            raise NotImplementedError 
    elif op == "Project":
        exprs = json_dict["exprs"]
        return(Project(input=build(json_dict["input"],FILEPATH),exprs=exprs))
    else:
        raise NotImplementedError 


def get_columns_from_expr(expr):
    """
    Recursively traverse an expression tree and return a set of all unique column references.
    - expr: dict like {"op": "GT", "left": {"col": "o.total"}, "right": {"const": "100", "type": "int"}}
    """

    cols = set()

    # Case 1: constant → no columns
    if "const" in expr:
        return cols

    # Case 2: column reference
    if "col" in expr:
        cols.add(expr["col"])
        return cols

    # Case 3: operator
    if "op" in expr:
        op = expr["op"]

        if op == "NOT":
            return get_columns_from_expr(expr["input"])

        # Binary operators → union of left and right
        left_cols = get_columns_from_expr(expr["left"])
        right_cols = get_columns_from_expr(expr["right"])
        return left_cols | right_cols

    # Unexpected structure
    raise ValueError(f"Invalid expression: {expr}")


def extract_required_columns(operator):
    dir = []
    if isinstance(operator, Operator):
        if isinstance(operator, Select):
            table_col = get_columns_from_expr(operator.left)
            dir.extend(table_col)
            table_col = get_columns_from_expr(operator.right)
            dir.extend(table_col)
        if isinstance(operator, Join) or isinstance(operator, HashJoin):
            dir.extend(get_columns_from_expr(operator.key1))
            dir.extend(get_columns_from_expr(operator.key2))
        if isinstance(operator, Project):
            for ex in operator.exprs:
                dir.extend(get_columns_from_expr(ex["expr"]))
        return(dir)
                
    else:
        return(dir)


def pushdown_projection(operator, parent_required=[]):
    if parent_required != []:
        parent_required = list(dict.fromkeys(parent_required))
    elif isinstance(operator, Project) or isinstance(operator, Select) or isinstance(operator, Limit):
        parent_required.extend(extract_required_columns(operator))
        pushdown_projection(operator.input,parent_required)
    elif isinstance(operator, Join) or isinstance(operator, HashJoin):
        parent_required.extend(extract_required_columns(operator))
        pushdown_projection(operator.input1,parent_required)
        pushdown_projection(operator.input2,parent_required)
    elif isinstance(operator, Scan):
        # This Scan should only provide columns needed by parents
        operator.required_columns = parent_required
        return operator

# this will be the first step of predicate pushdown
def link_op(op, parent=None):
    """
    Recursively set parent relationships for all operators in the tree.
    """
    
    if op is None:
        return None
    
    # Set parent for current operator
    op.parent = parent
    
    # Recursively link children based on operator type
    if isinstance(op, Scan):
        # Scan has no children
        return op
        
    elif isinstance(op, Select) or isinstance(op, Project) or isinstance(op, Limit):
        # These have a single input
        if hasattr(op, 'input'):
            link_op(op.input, op)
        return op
        
    elif isinstance(op, Join) or isinstance(op, HashJoin):
        # Join has two inputs
        if hasattr(op, 'input1'):
            link_op(op.input1, op)
        if hasattr(op, 'input2'):
            link_op(op.input2, op)
        return op
    
    else:
        # For any other operator type, try to link input if it exists
        if hasattr(op, 'input'):
            link_op(op.input, op)
        return op
        
def check_scan(op,dic):
    ### this gets the cols with its alias so we can compare
    list = []
    for col_table in op.schema["columns"]:
        col_name = f"{op.alias}.{col_table['name']}"
        list.append(col_name)
    
    ### this goes through the dir of selects and then if it is not soley relent on teh table will not add to list
    track_select = True
    select_list = []
    for select_obj, columns_select in dic.items(): ### get the select where we have the required cols
        for col_select in columns_select: 
            if col_select not in list:
                track_select = False
                break
        if(track_select == True):
            select_list.append(select_obj)
        track_select = True
    return(select_list)
            


def pushdown_predicate(operator,dic={}):
    if dic is None:
        dic = {}
    
    if isinstance(operator, Select):
        dic[operator] = extract_required_columns(operator) ### makes a dic with the select op as the key
        pushdown_predicate(operator.input,dic)

    if isinstance(operator, Project) or isinstance(operator, Limit):
        pushdown_predicate(operator.input,dic)
        
    if isinstance(operator, Join) or isinstance(operator, HashJoin): 
        pushdown_predicate(operator.input1,dic)
        pushdown_predicate(operator.input2,dic)

        
    if isinstance(operator, Scan):
        # get the selects that can be pusheddown and their predict
        selects = check_scan(operator,dic)
        predicate= []
        root = False
        past_child = None
        for select in selects:
            
            predicate.append([select.op,select.left,select.right])
            if select.parent is None:
                past_child = select.input
                past_child.parent = None
                ### wonky way to still get all the predicates and not return early
                root = True

            else:
                # Remove the Select by connecting its parent directly to its child
                parent = select.parent
                child = select.input
                
                # Update the parent's reference to point to the child
                if hasattr(parent, 'input') and parent.input == select:
                    parent.input = child
                elif hasattr(parent, 'input1') and parent.input1 == select:
                    parent.input1 = child
                elif hasattr(parent, 'input2') and parent.input2 == select:
                    parent.input2 = child
                
                # Update the child's parent reference
                child.parent = parent

        operator.row_requirments = predicate
        if(root):
            global plan_start
            plan_start = past_child
       
        ### now we change the select child and parent
        
        return(None)
    #######################

### this is used for the debugging of the predicate pushdown
def printop(op, indent=0):
    if op is None:
        return
    print("  " * indent + f"{op} (parent={getattr(op.parent, '__class__', None)})")
    
    if isinstance(op, (Select, Project, Limit)):
        printop(op.input, indent + 1)
    elif isinstance(op, Join) or isinstance(op, HashJoin):
        printop(op.input1, indent + 1)
        printop(op.input2, indent + 1)

def run(query_str,FILEPATH,OUTPUT_FILEPATH,projection,predicate):
    global plan_start
    
    query = json.loads(query_str)
    plan_start = build(json_dict=query,FILEPATH=FILEPATH)


    if(projection):
        print("true")
        pushdown_projection(plan_start,[])
    if(predicate):
        link_op(plan_start,None) 
        pushdown_predicate(plan_start,{})
    
    
    plan_start.open()

    rows= []
    while True:
        row = plan_start.next()
        if row is None:
            break
        rows.append(row)

    plan_start.close()
    
    #output 
    normalized_rows = []
    for row in rows:
        new_row = {}
        for k, v in row.items():
            if isinstance(v, tuple):  # ('3', 'int') -> '3'
                new_row[k] = v[0]
            else:  # e.g., computed fields like discounted_total
                new_row[k] = v
        normalized_rows.append(new_row)
    # Write to CSV
    with open(OUTPUT_FILEPATH, "w", newline="") as f:
        if normalized_rows:
            writer = csv.DictWriter(f, fieldnames=normalized_rows[0].keys())
            writer.writeheader()
            writer.writerows(normalized_rows)
        else:
            pass




