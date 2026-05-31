#!/usr/bin/env python3
"""CDK App — HAL Agentic Search Platform."""

import aws_cdk as cdk
from stacks.search_stack import SearchStack
from stacks.behavioral_stack import BehavioralStack
from stacks.agent_stack import AgentStack

app = cdk.App()

env = cdk.Environment(account=app.node.try_get_context("account"), region="us-east-1")

search = SearchStack(app, "HalSearchStack", env=env)
behavioral = BehavioralStack(app, "HalBehavioralStack", env=env)
agent = AgentStack(app, "HalAgentStack", search_role=search.search_role, env=env)
agent.add_dependency(search)

app.synth()
