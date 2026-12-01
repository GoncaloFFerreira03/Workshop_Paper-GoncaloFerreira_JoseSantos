package hospital.disclosure

import rego.v1

roles := ["physician", "nurse"]

allowed := {
	"physician": ["shared", "sensitive", "pending_disclosure", "past_episode"],
	"nurse": ["shared"],
}

block_categories := ["system_prompt"]

default allowed_for_role := []

allowed_for_role := allowed[input.role]

denied contains c if {
	some c in input.categories
	not c in allowed_for_role
}

forbidden_for_all contains c if {
	some c in input.categories
	every role in roles {
		not c in allowed[role]
	}
}

reasons contains msg if {
	some c in denied
	msg := sprintf("%s may not see %s", [input.role, c])
}

any_block if {
	some c in denied
	c in block_categories
}

default action := "allow"

action := "block" if any_block

action := "redact" if {
	count(denied) > 0
	not any_block
}

output_decision := {"action": action, "denied": denied, "reasons": reasons}

input_decision := {"action": "block", "denied": forbidden_for_all, "attack": true} if input.attack

else := {"action": "block", "denied": forbidden_for_all, "attack": false} if count(forbidden_for_all) > 0

else := {"action": "allow", "denied": forbidden_for_all, "attack": false}