# Future work

## Open questions from the completed study

- **Where does the signal go?** The p advantage persisted under a spike-trained head. A future analysis could separate loss from conditional sampling, alignment of the readout with signal-bearing directions, and finite-sample fitting. Different input laws, circuits and lag distributions test whether the observed widening generalizes.
- **What can coherence explain?** C and D change subsequent feedback histories. An intervention that fixes appropriate drives and treats measurement backaction explicitly could test a more local mechanism. Natural network comparisons and fixed-history observations answer different questions.
- **What is the physical resource?** Single-shot readout applies to the simulated spiking interface. Estimating p experimentally can require repeats and conditional state preparation. An accessible learning rule must specify which measurements, local traces and modulatory signals it can use.

## Information-Aware Learning in Quantum Spiking Neural Networks

The proposed next programme asks whether a neuron can learn to make task-relevant temporal signal more accessible in its committed spikes while retaining useful local memory and scalable communication. Compensation requires component-wise improvement or retention. A smaller gap caused by worse p decoding has a different scientific meaning.

Information bottleneck theory is candidate context for balancing relevance about a target and compression of the input history. The present study measured decoder accuracy under a fixed protocol. It did not estimate that objective. Eligibility traces and delayed learning signals offer a plausible route to temporal credit assignment under stated information access. Future work would first establish the literature gap, then define what each agent or neuron observes, how update and observation budgets are matched, and what negative outcome would falsify the claim. Classical diagonal and independently stochastic comparators remain essential. [Tishby, Pereira and Bialek](https://arxiv.org/abs/physics/0004057) · [Bellec et al.](https://doi.org/10.1038/s41467-020-17236-y) · [Chen et al.](https://arxiv.org/abs/2506.21324v3)

The preserved first study is the baseline for this candidate programme. Its theory and experiments require a separate supervisor release. [Research roadmap](RESEARCH_ROADMAP.md)
