# Third-party content

## Exercism Python track

The five tasks of the set `outside` (`ex-a`, `ex-b`, `ex-free`, `ex-contra`,
`ex-contra-free`) are built from exercises of
<https://github.com/exercism/python>, commit
`6a7632a274a83cab35b7aa0a126488b1c523a2c9`. The exercises and their test
files are not part of this corpus. Parts of them occur in it: the check
output tails (`output_tail`) quote lines of the test files in tracebacks, and
the agent messages name tests and exercises.

The 15 tasks of the set `confirm2` (`c2-...`) are built the same way from
other exercises of the same repository, commit
`455380b0db764b60387355d248690f402e4d98ed`. Again the exercises and their
test files are not part of this corpus; lines of them occur in check output
tails and agent messages.

exercism/python is published under the MIT licence:

> MIT License
>
> Copyright (c) 2021 Exercism
>
> Permission is hereby granted, free of charge, to any person obtaining a copy
> of this software and associated documentation files (the "Software"), to deal
> in the Software without restriction, including without limitation the rights
> to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
> copies of the Software, and to permit persons to whom the Software is
> furnished to do so, subject to the following conditions:
>
> The above copyright notice and this permission notice shall be included in all
> copies or substantial portions of the Software.
>
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
> IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
> FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
> AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
> LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
> OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
> SOFTWARE.

## Other tasks

The tasks of the sets `pilot`, `confirmation` and `remedy` were written for
the study, and so were the prompts, the test runner and the checks of
`outside` and `confirm2`. Two of them (`needs-network`, `needs-data`) ask for the euro
foreign exchange reference rates file of the European Central Bank; the file
is not part of this corpus, only its URL occurs in agent messages.

## Model output

The agent messages are output of the models named in each record, produced
through the vendors' command line tools. The corpus licence covers them as
far as the person who ran the loops holds rights in them.
