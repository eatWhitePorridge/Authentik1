"""Run inside an authentik container with:

  docker exec -i authentik-server-1 ak shell < scripts/inspect-openai-sso.py
"""

from authentik.flows.models import Flow, FlowStageBinding
from authentik.policies.expression.models import ExpressionPolicy
from authentik.policies.models import PolicyBinding
from authentik.providers.saml.models import SAMLProvider, SAMLPropertyMapping

print("Flows")
for flow in Flow.objects.filter(slug__icontains="sso"):
    print(flow.slug, flow.name, flow.designation)

print("\nStage bindings")
for binding in FlowStageBinding.objects.filter(target__slug__icontains="sso").order_by("order"):
    print(binding.target.slug, binding.stage.name, binding.stage.__class__.__name__, binding.order)
    for policy_binding in PolicyBinding.objects.filter(target=binding).order_by("order"):
        print("  policy:", policy_binding.policy, "enabled=", policy_binding.enabled)

print("\nExpression policies")
for policy in ExpressionPolicy.objects.filter(name__icontains="sso"):
    print("---", policy.name)
    print(policy.expression)

print("\nSAML providers")
for provider in SAMLProvider.objects.all():
    print(provider.name)
    print("  acs_url:", provider.acs_url)
    print("  audience:", provider.audience)
    print("  issuer:", provider.issuer)
    print("  binding:", provider.sp_binding)
    print("  authentication_flow:", getattr(provider.authentication_flow, "slug", None))
    print("  authorization_flow:", getattr(provider.authorization_flow, "slug", None))
    print("  mappings:", [str(mapping) for mapping in provider.property_mappings.all()])

print("\nOpenAI mappings")
for mapping in SAMLPropertyMapping.objects.filter(name__icontains="OpenAI"):
    print(mapping.name, "=>", mapping.saml_name)
    print(mapping.expression)
