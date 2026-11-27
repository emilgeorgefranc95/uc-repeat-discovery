/**
 * 1-Click Google Form Builder — Urban Company Part 3 Customer Survey (12 Questions)
 *
 * How to run (takes ~15 seconds):
 * 1. Go to https://script.google.com -> Click "New project"
 * 2. Delete any placeholder code and paste this entire script
 * 3. Click the Run button (▶) -> Review permissions -> Allow (Google Forms only)
 * 4. Open Execution Log at the bottom to copy your Form Edit URL and Shareable Respondent URL!
 */
function createUrbanCompanySurveyForm() {
  var form = FormApp.create('Quick 2-Minute Study: How Indian Households Handle Home Services');
  form.setDescription(
    'This is an anonymous 2-minute product research survey about home and personal-care services ' +
    '(cleaning, AC/appliance repair, salon at home, plumbing, electrical, pest control).\n\n' +
    'Privacy note: Please do NOT share any phone numbers, home addresses, invoices, or booking screenshots.'
  );
  form.setCollectEmail(false);
  form.setAllowResponseEdits(false);
  form.setProgressBar(true);

  // Q1 (Screener + Anchor Category with auto-exit branching if not used in last 6 months)
  var q1 = form.addMultipleChoiceItem();
  q1.setTitle(
    '1. Thinking of a paid Urban Company service you completed in the last 6 months ' +
    '(excluding InstaHelp / 15-min instant househelp), which service did you book?'
  ).setRequired(true);

  // Section 2 holds Q2-Q12 so Q1 can cleanly exit non-qualifying respondents
  var sec2 = form.addPageBreakItem().setTitle('Your Experience & The 90 Days After');

  q1.setChoices([
    q1.createChoice('Salon, haircut, spa, or grooming at home', sec2),
    q1.createChoice('Home cleaning (bathroom, kitchen, sofa, deep clean)', sec2),
    q1.createChoice('AC or home appliance service / repair', sec2),
    q1.createChoice('Plumbing, electrical, or carpentry', sec2),
    q1.createChoice('Pest control or painting', sec2),
    q1.createChoice(
      'I have not completed a core Urban Company booking in the last 6 months',
      FormApp.PageNavigationType.SUBMIT
    )
  ]);

  // Q2
  form.addMultipleChoiceItem()
    .setTitle('2. Roughly how many Urban Company bookings have you completed in total so far?')
    .setChoiceValues([
      'Just 1 booking',
      '2 to 3 bookings',
      '4 to 7 bookings',
      '8 or more bookings'
    ])
    .setRequired(true);

  // Q3
  form.addMultipleChoiceItem()
    .setTitle('3. Which best describes your household?')
    .setChoiceValues([
      'Living alone or with flatmates (Tier-1 metro)',
      'Working couple / nuclear family (Tier-1 metro)',
      'Family with kids or elderly parents (Tier-1 metro)',
      'Tier-2 / smaller city household'
    ])
    .setRequired(true);

  // Q4
  form.addMultipleChoiceItem()
    .setTitle('4. What triggered you to book that service on Urban Company?')
    .setChoiceValues([
      'Something broke or needed urgent fixing',
      'Seasonal or festival prep (summer AC, Diwali, monsoon)',
      'Routine upkeep (regular grooming, periodic cleaning)',
      'Guests coming over, moving house, or renovation',
      'Just wanted to try it for the first time'
    ])
    .setRequired(true);

  // Q5
  form.addMultipleChoiceItem()
    .setTitle('5. Overall, how did that booking go?')
    .setChoiceValues([
      'Went smoothly — no real problems',
      'Finished okay, with minor hassles (timing, app, or add-ons)',
      'Bad experience, cancellation, or refund'
    ])
    .setRequired(true);

  // Q6
  form.addMultipleChoiceItem()
    .setTitle(
      '6. Comparing what the Urban Company app showed before booking vs. what happened on-site ' +
      '(add-on quotes or exclusions) and after payment (warranty clarity or support), how did it feel?'
    )
    .setChoiceValues([
      'Completely clear — matched what I expected',
      'Mostly clear, with small surprises on what was included/excluded',
      'Confusing around on-site add-ons, exclusions, or warranty coverage',
      'Had a follow-up question/issue and felt stuck with automated chat support'
    ])
    .setRequired(true);

  // Q7
  form.addMultipleChoiceItem()
    .setTitle(
      '7. Within 3 months (90 days) after that booking, did you complete another paid Urban Company booking? ' +
      '(Do not count redos, warranty visits, or refunded bookings.)'
    )
    .setChoiceValues([
      'Yes — for the same type of service',
      'Yes — for a different type of service',
      'No — I did not book Urban Company again within 3 months'
    ])
    .setRequired(true);

  // Q8
  form.addCheckboxItem()
    .setTitle('8. In the 3 months after that booking, which of these needs came up in your home? (Select all that apply)')
    .setChoiceValues([
      'Salon, haircut, or grooming',
      'Bathroom, kitchen, sofa, or home cleaning',
      'AC, fridge, RO, or appliance check/repair',
      'Plumbing, electrical, or carpentry fix',
      'Pest control or painting',
      'None of these came up'
    ])
    .setRequired(true);

  // Q9
  form.addCheckboxItem()
    .setTitle('9. For the needs that came up in those 3 months, who did you mostly use? (Select all that apply)')
    .setChoiceValues([
      'Local technician, electrician, plumber, or neighbourhood parlour',
      'Regular househelp / maid',
      'Contact from society WhatsApp group, MyGate, or neighbour/family',
      'Called a previous Urban Company professional directly outside the app',
      'Handled it myself / DIY',
      'Another app (NoBroker, Yes Madam, etc.)',
      'Used Urban Company for everything I needed'
    ])
    .setRequired(true);

  // Q10 (Checkboxes with max-2 validation)
  var maxTwoValidation = FormApp.createCheckboxValidation()
    .setHelpText('Please select at most 2 main reasons.')
    .requireSelectAtMost(2)
    .build();

  form.addCheckboxItem()
    .setTitle('10. When you didn\'t book Urban Company for a need in those 3 months, what were the main reasons? (Pick up to 2)')
    .setChoiceValues([
      'I only think of Urban Company for that one service I used before',
      'I didn\'t realize Urban Company offered the other service I needed',
      'Needs don\'t come up often enough / I kept putting it off',
      'I wanted the same trusted professional from before and couldn\'t easily rebook them',
      'Unsure what\'s included or worried about on-site add-ons / exclusions',
      'App friction (no convenient slots, cart minimums, or hard to reach human support)',
      'My local contact / parlour / WhatsApp referral was quicker or already trusted',
      'Felt expensive compared to local options',
      'Bad previous experience with service quality',
      'Not applicable — I booked Urban Company again'
    ])
    .setValidation(maxTwoValidation)
    .setRequired(true);

  // Q11
  form.addMultipleChoiceItem()
    .setTitle('11. In general, how does your household handle home services?')
    .setChoiceValues([
      'Planned: We schedule regular upkeep ahead of time',
      'Reactive: We book only when something breaks or gets noticeably dirty',
      'Avoidant: We keep postponing until it can\'t be delayed anymore'
    ])
    .setRequired(true);

  // Q12
  form.addParagraphTextItem()
    .setTitle(
      '12. Ignoring discounts or coupons, what one thing would make you think of Urban Company first ' +
      'the next time something comes up at home?'
    )
    .setRequired(false);

  // Optional follow-up interview opt-in
  form.addTextItem()
    .setTitle(
      'Optional: Open to a quick 15-minute chat to share your experience? ' +
      'Leave a first name + email only (please do NOT share phone numbers, addresses, or booking details).'
    )
    .setRequired(false);

  Logger.log('FORM CREATED SUCCESSFULLY!');
  Logger.log('Edit URL: ' + form.getEditUrl());
  Logger.log('Shareable Respondent URL: ' + form.getPublishedUrl());
}
