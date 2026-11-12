# AI and your personal data: prompts, training and retention

## What happens to a prompt

When you send a message to an AI service, the text is transmitted to the provider and processed to produce a response. Beyond that, practice depends on the product and the account type. Consumer chatbots and business or API products often have different terms for retention and for whether inputs are used to improve models. Some providers offer controls to opt out of training, and some offer zero data retention for business traffic.

There is no universal rule. Read the provider's privacy policy and data-control documentation for the specific product you are using.

## Risks worth knowing

- **Confidential information.** Pasting client data, internal code, or personal records into a consumer chatbot may send it to a third party, and it may be retained. Use a business or API product with appropriate terms for sensitive work.
- **Training use.** If inputs can be used for training, information may influence future model behaviour in ways you cannot inspect or delete item by item.
- **Memories and history.** Some assistants store conversation history or "memory" to personalise responses. Review and clear these features if they are not needed.
- **Human review.** Some providers use sampled conversations for quality review unless you opt out or use a product that excludes it.
- **Third-party plugins and tools.** A tool the model calls may receive your content and have its own retention policy.

## Practical guidance

1. Do not paste credentials, OTPs, financial account numbers, or health records into a general-purpose chatbot.
2. Remove names, addresses, and other identifiers before sending an example, and use synthetic data where possible.
3. Prefer business or API products with clear retention terms for work data.
4. Turn off training or history features where the provider offers it, and check the setting after updates.
5. Review connected integrations and revoke ones you do not use.
6. Remember that model output can be wrong; do not treat it as a verified fact or professional advice.
7. For this project itself, conversation history is in memory only and message content is not logged.

## Questions to ask any AI provider

- Is my input used for training, and can I opt out?
- How long is it retained, and is there a zero-retention option?
- Is it reviewed by humans, and under what conditions?
- Which subprocessors and regions are involved?
- Can I delete stored conversations and memories?

## Important limitations

Policies change, and the same company can apply different terms to different products. A provider's statement that it "does not train on your data" may not cover all features. Verify against the current official policy rather than a summary.

Educational information only, not legal advice.
