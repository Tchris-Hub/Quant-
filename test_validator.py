from src.llm.prompts import PromptManager
import json

pm = PromptManager()

# Test Case 1: Clean JSON
good_json = '{"action": "HOLD", "rationale": "Test"}'
print(f"Test 1 (Good): {pm.validate_response(good_json)}")

# Test Case 2: Markdown wrapped
markdown_json = '```json\n{"action": "HOLD", "rationale": "Markdown"}\n```'
print(f"Test 2 (Markdown): {pm.validate_response(markdown_json)}")

# Test Case 3: Trailing text (The one causing issues usually)
trailing_text = '{"action": "HOLD", "rationale": "Trailing"} some justification here'
print(f"Test 3 (Trailing): {pm.validate_response(trailing_text)}")

# Test Case 4: Comments (Phi-3.5 likes to do this)
comment_json = '{\n"action": "HOLD", // Holding because...\n"rationale": "Comment"}'
# Note: Pydantic validation might fail on missing fields, but we want to see if JSON parses.
# We'll expect validation error but NOT parsing error.
print(f"Test 4 (Comments): {pm.validate_response(comment_json)}")

# Test Case 5: Nested Braces
nested_json = '{"action": "HOLD", "rationale": "Nested {brace} test"}'
print(f"Test 5 (Nested): {pm.validate_response(nested_json)}")
