// SPDX-License-Identifier: MIT
public final class CompilerProbe {
    public static void main(String[] args) {
        int expected = 0xa5581c3d;
        int rotated = Integer.rotateLeft(0x1234, 5) ^ 0xa55a5aa5;
        int selected = (rotated & 1) != 0 ? rotated + 7 : rotated - 3;
        int actual = selected + 0x11;
        if (actual != expected) throw new AssertionError(actual);
        System.out.println("jdk.compiler module compiled and ran fixture: " + Integer.toUnsignedString(actual, 16));
    }
}
