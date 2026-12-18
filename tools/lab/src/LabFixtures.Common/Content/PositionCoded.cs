using System.Buffers.Binary;

namespace LabFixtures.Content;

/// <summary>
/// Content that says where it is: every 512-byte unit carries its own byte offset, so a reader that maps an offset wrongly (wrong
/// interleave, column order, parity rotation) is told which offset it really read, not only that a hash differs. Written to the raw
/// device of a Storage Spaces virtual disk by spaces-fixture, and decoded by the parser's tests.
/// <para>Unit layout (little-endian), format version 1:</para>
/// <list type="table">
/// <item><term>0, 8</term><description>"SPFXUNIT"</description></item>
/// <item><term>8, 4</term><description>seed (one per fixture)</description></item>
/// <item><term>12, 4</term><description>space index (one per virtual disk of the fixture)</description></item>
/// <item><term>16, 8</term><description>byte offset of the unit in the virtual disk</description></item>
/// <item><term>24, 8</term><description>the offset's complement</description></item>
/// <item><term>32, 480</term><description>60 u64 words of an xorshift64 stream started from (seed, space, offset)</description></item>
/// </list>
/// </summary>
public static class PositionCoded
{
    public const int UnitSize = 512;

    public const int FormatVersion = 1;

    private static ReadOnlySpan<byte> Magic => "SPFXUNIT"u8;

    /// <summary>Fills <paramref name="buffer"/> (a whole number of units) as the content at <paramref name="offset"/> of space <paramref name="space"/>.</summary>
    public static void Fill(Span<byte> buffer, ulong offset, uint seed, uint space)
    {
        if (buffer.Length % UnitSize != 0 || offset % UnitSize != 0)
        {
            throw new ArgumentException("The buffer and offset must be whole 512-byte units.");
        }

        for (var at = 0; at < buffer.Length; at += UnitSize, offset += UnitSize)
        {
            WriteUnit(buffer.Slice(at, UnitSize), offset, seed, space);
        }
    }

    private static void WriteUnit(Span<byte> unit, ulong offset, uint seed, uint space)
    {
        Magic.CopyTo(unit);
        BinaryPrimitives.WriteUInt32LittleEndian(unit[8..], seed);
        BinaryPrimitives.WriteUInt32LittleEndian(unit[12..], space);
        BinaryPrimitives.WriteUInt64LittleEndian(unit[16..], offset);
        BinaryPrimitives.WriteUInt64LittleEndian(unit[24..], ~offset);
        var state = Start(seed, space, offset);
        for (var at = 32; at < UnitSize; at += 8)
        {
            state = Next(state);
            BinaryPrimitives.WriteUInt64LittleEndian(unit[at..], state);
        }
    }

    /// <summary>
    /// Decodes one unit: true when it is a well-formed unit (magic, complement and the whole stream match), with the seed, space and
    /// offset it was written for. A reader compares those with what it meant to read.
    /// </summary>
    public static bool TryDecode(ReadOnlySpan<byte> unit, out uint seed, out uint space, out ulong offset)
    {
        seed = 0;
        space = 0;
        offset = 0;
        if (unit.Length < UnitSize || !unit[..8].SequenceEqual(Magic))
        {
            return false;
        }

        seed = BinaryPrimitives.ReadUInt32LittleEndian(unit[8..]);
        space = BinaryPrimitives.ReadUInt32LittleEndian(unit[12..]);
        offset = BinaryPrimitives.ReadUInt64LittleEndian(unit[16..]);
        if (BinaryPrimitives.ReadUInt64LittleEndian(unit[24..]) != ~offset)
        {
            return false;
        }

        var state = Start(seed, space, offset);
        for (var at = 32; at < UnitSize; at += 8)
        {
            state = Next(state);
            if (BinaryPrimitives.ReadUInt64LittleEndian(unit[at..]) != state)
            {
                return false;
            }
        }

        return true;
    }

    /// <summary>The first unit of <paramref name="buffer"/> that is not the expected content at <paramref name="offset"/>, or -1.</summary>
    public static long FirstMismatch(ReadOnlySpan<byte> buffer, ulong offset, uint seed, uint space)
    {
        for (var at = 0; at + UnitSize <= buffer.Length; at += UnitSize)
        {
            var expected = offset + (ulong)at;
            if (!TryDecode(buffer.Slice(at, UnitSize), out var s, out var p, out var o) || s != seed || p != space || o != expected)
            {
                return at;
            }
        }

        return -1;
    }

    // splitmix64 of the three inputs, never 0 (xorshift64 would stay at 0).
    private static ulong Start(uint seed, uint space, ulong offset)
    {
        var z = (((ulong)seed << 32) | space) ^ (offset * 0x9E3779B97F4A7C15UL);
        z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9UL;
        z = (z ^ (z >> 27)) * 0x94D049BB133111EBUL;
        z ^= z >> 31;
        return z == 0 ? 0x9E3779B97F4A7C15UL : z;
    }

    private static ulong Next(ulong x)
    {
        x ^= x << 13;
        x ^= x >> 7;
        x ^= x << 17;
        return x;
    }
}
