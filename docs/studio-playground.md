# Build → Agent Playground

Use an author session in the disposable Studio lab. [Create a managed agent](studio-agent-builder.md) first. The upper panel uses saved, unarchived agents. The shared practice agent below has its own configuration, evaluation and offline staging controls. Both spend from the same lab allowance.

## Compare two versions

1. Select an agent and version. Open **Effective configuration** to inspect bindings, instructions, the rendered topic, limits, refusal terms and cases.
2. Enter a synthetic topic such as `warranty`. **Run preview** expects an answer. Add `90 days` to **Answer contains** to check a case-insensitive substring. Each field accepts up to 128 UTF-8 bytes. A smaller agent input limit can trigger an input-limit outcome.
3. Switch versions and run again. **Compare latest with** displays an earlier experiment alongside the current result. Check the output, trace, estimated synthetic cost, tokens and elapsed time. A changed reference can invalidate an old text check.
4. Change **Tool** to **None** or change the simulated response style. **Preview suite** uses the version's saved inputs and assertions, including expected refusals. **Reset overrides** restores the selected version's bindings.
5. Return to Agents to save changes and **Run saved suite** for release evidence. Playground never qualifies a version.

![Two warranty versions compared](qa/playground-comparison.png)

Each case costs one lab unit and starts with empty memory. A preview advances the fleet revision. Refresh other open agent editors before editing. If a response is lost, review the work counter after **Refresh agents** before deciding whether to run again. The last eight experiments live only on this page. Clearing history leaves server audit entries and work usage intact. Reviewer sessions cannot access managed previews.

The simulator has fixed offline handlers. These checks cover literal outputs and policy behavior. They cannot establish live model quality. [Verification record](qa/studio-playground.md).
