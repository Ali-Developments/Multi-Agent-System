import { Check, Plus } from "lucide-react";
import {
  Button,
  CheckList,
  CheckRow,
  EmptyPanel,
  ErrorPanel,
  EvidenceRef,
  InputField,
  Panel,
  Pipeline,
  Verdict,
} from "../components/ui";
import { PageHead } from "./PageHead";

/** Reference page for the building blocks. Not in the navigation: open /design. */
export function DesignPage() {
  return (
    <>
      <PageHead title="Components">Every building block in the shell, in both themes.</PageHead>
      <div className="stack">
        <Panel title="Buttons">
          <div className="gallery-row">
            <Button variant="primary" icon={<Plus className="icon" aria-hidden="true" />}>
              Request review
            </Button>
            <Button>Secondary</Button>
            <Button variant="quiet">Quiet</Button>
            <Button disabled>Disabled</Button>
          </div>
        </Panel>

        <Panel title="Input">
          <div className="stack-sm" style={{ maxInlineSize: 420 }}>
            <InputField
              label="Repository URL"
              hint="The repository you forked for this ticket."
              placeholder="github.com/you/tinydb"
            />
            <InputField
              label="Pull request number"
              defaultValue="abc"
              error="Enter the number only, for example 42."
            />
          </div>
        </Panel>

        <Panel title="Pipeline">
          <div className="stack-sm">
            <Pipeline current={2} />
            <Pipeline current={null} />
          </div>
        </Panel>


        <Panel title="Verdicts and checks">
          <div className="gallery-row" style={{ gap: 32, marginBlockEnd: 16 }}>
            <Verdict kind="pass" />
            <Verdict kind="changes" />
            <Verdict kind="fail" />
            <Verdict kind="pending" />
          </div>
          <CheckList label="Example checks">
            <CheckRow kind="pass" label="Existing tests still pass" />
            <CheckRow kind="changes" label="Cache is cleared on write" detail="The fix handles update but not delete.">
              <EvidenceRef type="Static analysis" reference="cache.py:58" />
            </CheckRow>
            <CheckRow kind="fail" label="Query returns the right document">
              <EvidenceRef type="Executed test" reference="test_queries.py:112" />
            </CheckRow>
            <CheckRow kind="pending" label="Code review" />
          </CheckList>
        </Panel>

        <Panel title="Evidence">
          <div className="stack-sm">
            <EvidenceRef type="Static analysis" reference="cache.py:58" />
            <EvidenceRef type="Document evidence" reference="ticket.md:12" />
            <EvidenceRef type="Executed test" reference="test_queries.py:112" />
          </div>
        </Panel>


        <div className="team-grid">
          <EmptyPanel
            title="Empty panel"
            action={<Button icon={<Check className="icon" aria-hidden="true" />}>Action</Button>}
          >
            Says what is missing and what to do about it.
          </EmptyPanel>
          <ErrorPanel title="Could not load tickets" action={<Button>Try again</Button>}>
            The server did not answer. Check your connection, then try again.
          </ErrorPanel>
        </div>
      </div>
    </>
  );
}
