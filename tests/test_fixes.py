#!/usr/bin/env python3
# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""
Quick Fix Verification Test
Creator: Mahesh Vaikri

Tests the specific issues that were fixed.
"""

def _run_size_parsing():
    """Test the fixed Size.parse method."""
    print("[TEST] Testing Size.parse fixes...")
    
    try:
        from maple.core.types import Size
        
        # Test cases that were failing
        test_cases = [
            ("4GB", 4 * 1024 * 1024 * 1024),
            ("1KB", 1024),
            ("2MB", 2 * 1024 * 1024),
            ("1TB", 1024 * 1024 * 1024 * 1024),
            ("100B", 100),
            ("0.5GB", int(0.5 * 1024 * 1024 * 1024)),
            ("1024", 1024),  # Plain number
        ]
        
        for input_val, expected in test_cases:
            result = Size.parse(input_val)
            assert result == expected, f"Size.parse('{input_val}') = {result}, expected {expected}"
            print(f"  [PASS] {input_val} -> {result:,} bytes")
        
        print("[PASS] Size.parse fixes verified!")
        return True
        
    except Exception as e:
        print(f"[FAIL] Size.parse test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_size_parsing():
    """Test the fixed Size.parse method without returning a pytest value."""
    assert _run_size_parsing() is True

def test_security_imports():
    """Test the fixed security module imports."""
    from maple.security.link import LinkManager, Link, LinkState
    from maple.security.encryption import EncryptionManager

    # Test encryption manager instantiation
    config = type('Config', (), {'permissions': {}})()
    encryption_manager = EncryptionManager(config)
    assert encryption_manager is not None

    # Test link manager
    link_manager = LinkManager()
    assert link_manager is not None

    # Test basic link functionality
    link = Link("agent_a", "agent_b")
    assert link.agent_a == "agent_a"
    assert link.state == LinkState.INITIATING

    # Test link establishment
    initiated_link = link_manager.initiate_link("agent_a", "agent_b")
    result = link_manager.establish_link(initiated_link.link_id)
    assert result.is_ok()
    established = result.unwrap()
    assert established.state == LinkState.ESTABLISHED

def main():
    """Run the fix verification tests."""
    print("MAPLE MAPLE Fix Verification Tests")
    print("Creator: Mahesh Vaikri")
    print("=" * 50)
    
    tests = [_run_size_parsing, test_security_imports]
    passed = 0
    failed = 0
    
    for test in tests:
        try:
            if test():
                passed += 1
            else:
                failed += 1
        except Exception as e:
            print(f"[FAIL] Test {test.__name__} crashed: {e}")
            failed += 1
        print()
    
    print("=" * 50)
    print(f"[STATS] Fix Verification: {passed} passed, {failed} failed")
    
    if failed == 0:
        print("[SUCCESS] All fixes verified! Issues resolved.")
        print("Now run: python test_basic.py")
    else:
        print("[WARN]  Some fixes failed verification.")

if __name__ == "__main__":
    main()
