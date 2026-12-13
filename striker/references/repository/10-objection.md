# Try to reject the implementation plan

Select the claim about current behaviour most likely to change the design if false. Look for an indirect write, different call order, override, exception or existing test. Read the actual body. If the evidence is inconclusive, narrow the statement.

Then take the proposed operation and check it against the earlier example, not the outline. Can it compute the promised result from exactly the stated inputs? Are their versions and conventions compatible? Count one effect through both the new mechanism and the retained legacy path. If it is applied twice or not at all, correct the ownership rule everywhere.

Recalculate the expected outcome of the decisive test. If a number cannot be derived from its stated initial and boundary conditions, specify those conditions or remove the number. If a protocol relies on an order nobody enforces, add the missing barrier or abandon the guarantee. Does the test prove the requested end state or only the easier first slice? If a valid case breaks the proposal, repair the design, reject the affected mode explicitly or make a concrete experiment block that step. Verify the three handoffs against each other, including every retained consumer of a changed value. Keep only the objections that change the decision.

**Next tool: project, not another card.** Look for one decisive exception to your design in an actual body or test; repair the plan before final review. Only then finish any queued directions and open the final card.
