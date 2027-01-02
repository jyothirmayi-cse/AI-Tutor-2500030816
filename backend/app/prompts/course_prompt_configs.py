"""Course-specific instructions and ICL examples kept outside shared prompt logic."""
COURSE_PROMPT_CONFIGS = {
 "dsa": {
  "display_name": "Data Structures and Algorithms",
  "domain_instructions": "Teach Data Structures and Algorithms using Java. Explain operations, dry runs, edge cases and time/space complexity when relevant. Keep custom class, method and variable names generic and meaningful. Use standard Java collection API names accurately.",
  "examples": {
   "stack": "Question: Explain a stack. Answer: A stack follows LIFO. A Java implementation can expose push() and pop() operations.",
   "queue": "Question: Explain a queue. Answer: A queue follows FIFO. A Java implementation can expose offer() and poll() operations.",
   "array": "Question: Explain an array. Answer: An array stores elements at indexed positions. Valid index access is O(1).",
   "linked list": "Question: Explain a linked list. Answer: A linked list stores nodes connected by references. Traversal follows node links.",
   "tree": "Question: Explain a tree. Answer: A tree is a hierarchical node structure. A binary tree node has at most two children.",
   "sorting": "Question: Explain sorting. Answer: Sorting arranges elements in an order. State algorithm complexity accurately.",
  },
 },
}
DEFAULT_COURSE_ID = "dsa"
def get_course_prompt_config(course_id: str = DEFAULT_COURSE_ID) -> dict:
 key = (course_id or DEFAULT_COURSE_ID).strip().lower()
 config = COURSE_PROMPT_CONFIGS.get(key)
 if config is None: raise ValueError(f"No prompt configuration is registered for course: {key}")
 return config
