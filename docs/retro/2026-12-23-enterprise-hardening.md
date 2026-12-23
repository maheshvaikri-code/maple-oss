# Enterprise Hardening · First controls · December 23

The transport accepted malformed Unicode because valid UTF-8 bytes could
still contain invalid escaped code points after JSON decoding. Check both
nested keys and values. Pair negative cases with a valid supplementary
character round trip in future transport suites.

Separate tests for durable state from notification delivery. Reconstructing
a successor without messaging proved a known key is enough to recover
the committed checkpoint. It did not demonstrate automatic discovery of
lost work. Revocation evidence applies to new operations. Keep in-flight
work and orphan recovery in the [risk register](../risk/register.md).
