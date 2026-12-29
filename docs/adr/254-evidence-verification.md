# 254 · Detached evidence for qualification builds

Chief Architect decision. A self-recomputed hash cannot establish who signed it. Embedding trust in a bundle would let a replacement signer nominate itself. Separate the trust anchor and expected revision and run from the received signature. Use the existing cryptography Ed25519 implementation on deterministic evidence. Keep the earlier v1 manifest unchanged.

Head of Data G1 sign-off. The trusted checkout supplies lock inputs, license, notice, runtime source and the three-file synthetic enterprise manifest. The build supplies two archives. Sign only content hashes and nonsecret version and run metadata. No evidence service or persistent credential. The operator owns retention for independently archived signatures and public trust anchors.

CISO G1 sign-off. Use stable private build inputs, bounded archive reads, exact artifact sets, standard library digest functions and existing signature verification. Verify the exact message reconstructed from local inputs. Never import or execute submitted archives in the verifier. The hosted exercise generates only a disposable test key. Its separate verifier receives public information only. The job controls both processes, so this cannot establish an independent organizational signer. No risk exception or compliance claim.
