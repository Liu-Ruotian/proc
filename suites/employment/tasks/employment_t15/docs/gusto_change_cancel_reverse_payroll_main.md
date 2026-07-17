# Web Document

## Metadata

- title: Change, cancel, or reverse a payroll or payment (for admins)
- url: https://support.gusto.com/article/106621949100000/change-cancel-or-reverse-a-payroll-or-payment-for-admins
- source: Gusto Help Center
- domain: support.gusto.com

## Content

# Change, cancel, or reverse a payroll or payment

The action available for a payroll depends on its current processing status. A payroll that has not yet been submitted can still be edited. After submission, the key distinction is whether Gusto has already debited the employer's bank account.

## Determine the action from the payroll status

- **Submitted, not yet debited:** cancel the payroll and resubmit it.
- **Debited and processed:** use the processed-payroll change or reversal flow; an off-cycle payroll may be needed afterward in some correction cases.
- **More than five business days after the check date:** reversal options are more limited and Gusto support may be required.

A payroll is treated as processed when the employer bank account is debited for net payroll and taxes. Submission by itself does not mean processing is complete. In pay history, a visible **Cancel** control indicates that the payroll has not yet been debited. If the payroll instead shows a processed-payroll change option, the debit has already occurred.

## Match the correction method to the mistake

Different payroll mistakes require different correction methods.

- If a team member was **underpaid**, an off-cycle payroll can be used to pay the difference.
- If a separate **correction payment** is needed, an off-cycle payroll can be used.
- If a team member was **overpaid**, the available correction depends on the type and timing of the error.
- If someone **should not have been paid at all**, the processed-payroll flow can lead to reversal.
- If the problem is a bank-account error, tax withholding issue, time-off balance, work address, or another configuration issue, changing or reversing the payroll may not be the right solution.

Changing wages, benefits, taxes, or similar settings is generally a forward-looking action. Those changes apply to later payrolls and are not automatically a correction for a payment that has already been processed.

## Before reversing a processed payment

A reversal is a consequential recovery action. It should be used only for a mistake that actually requires reversal.

For a direct-deposit reversal within the available window, Gusto can make one attempt to recover the funds through the banking system. The bank attempts the recovery over the next one to two business days. If the attempt succeeds, returned funds generally reach the employer account later. If it fails, the employer must work directly with the team member to recover the money.

The affected team member should be told before a reversal because a pullback from the bank account can cause confusion or overdraft fees. Gusto can attempt the bank pullback only once.

Other items connected to the payroll may need separate handling:

- benefit deductions may need to be collected later;
- some HSA, DCFSA, or retirement contributions may have separate constraints;
- state overpayment law may affect what an employer may do;
- accounting integrations may need reconciliation after the reversal.

A partial reversal also has consequences for later changes: after reversing one team member from a payroll, further reversals from the same payroll may require additional help.

## Cancel an unprocessed payroll

An unprocessed payroll can be canceled while Gusto has not yet debited the employer bank account. If the payroll was submitted early, cancellation may still be available.

To check:

1. Go to **Pay**.
2. Open **View pay history**.
3. Find the payroll by check date.
4. If a red **Cancel** control appears, the payroll can still be canceled.
5. Cancel the payroll and confirm.

For a regular payroll, entered payroll data is saved so the payroll can be run again after cancellation.

## Reverse one team member from a processed payroll

For a processed payroll, the administrator can open the team member's pay history and start the processed-payroll change flow for the relevant paystub. The administrator then identifies the problem and follows the prompts for the supported change.

After a reversal is submitted:

- an ACH return request is sent to the team member's bank;
- recovery normally takes one to two business days to attempt;
- successful returned net pay reaches the employer account later;
- a failed pullback requires direct recovery from the team member;
- payroll reporting is adjusted to reflect the reversal;
- a corrected off-cycle payroll may be needed if the team member is still owed pay.

The correct correction path therefore depends on both the mistake itself and the payroll's current processing state.
