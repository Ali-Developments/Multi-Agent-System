/** What the AI does and never does, in the learner's words. Facts from the Workflow doc. */
export const AI_DOES = [
  "Answers your questions about the ticket.",
  "Gives hints when you are stuck, one step at a time.",
  "Runs the tests on the commit you send for review.",
  "Checks your work against each acceptance criterion, and shows why.",
  "Reviews your code line by line, like a senior engineer would.",
];

export const AI_NEVER = [
  "Writes your code for you.",
  "Shows you the test code or a model answer.",
  "Gives you a score without showing why.",
  "Closes a ticket while a blocking comment is still open.",
];

/** The three conditions that complete a ticket. */
export const COMPLETION_GATE = [
  "All tests pass on your latest commit.",
  "No blocking comment is left open.",
  "Your pull request is merged.",
];
