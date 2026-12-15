# endpoints

These functions write to and read from libhal's USB endpoints. They take a plain
buffer or a scatter span.

## Writing

```{doxygenfunction} hal::usb::write(control_endpoint &p_endpoint, mem::scatter_span<hal::byte const> p_data_out, time_duration p_time_limit)
```

```{doxygenfunction} hal::usb::write(control_endpoint &p_endpoint, std::span<hal::byte const> p_data_out, time_duration p_time_limit)
```

```{doxygenfunction} hal::usb::write(in_endpoint &p_endpoint, mem::scatter_span<hal::byte const> p_data_out, time_duration p_time_limit)
```

```{doxygenfunction} hal::usb::write(in_endpoint &p_endpoint, std::span<hal::byte const> p_data_out, time_duration p_time_limit)
```

```{doxygenfunction} hal::usb::write(in_endpoint &p_endpoint, time_duration p_time_limit, mem::spanable auto... p_data_out)
```

```{doxygenfunction} hal::usb::write_and_flush(control_endpoint &p_endpoint, mem::scatter_span<hal::byte const> p_data_out, time_duration p_time_limit)
```

```{doxygenfunction} hal::usb::write_and_flush(control_endpoint &p_endpoint, std::span<hal::byte const> p_data_out, time_duration p_time_limit)
```

```{doxygenfunction} hal::usb::write_and_flush(in_endpoint &p_endpoint, mem::scatter_span<hal::byte const> p_data_out, time_duration p_time_limit)
```

```{doxygenfunction} hal::usb::write_and_flush(in_endpoint &p_endpoint, std::span<hal::byte const> p_data_out, time_duration p_time_limit)
```

```{doxygenfunction} hal::usb::write_and_flush(in_endpoint &p_endpoint, time_duration p_time_limit, mem::spanable auto... p_data_out)
```

## Reading

```{doxygenfunction} hal::usb::read(out_endpoint &p_endpoint, mem::scatter_span<hal::byte> p_data_in)
```

```{doxygenfunction} hal::usb::read(out_endpoint &p_endpoint, std::span<hal::byte> p_data_in)
```

```{doxygenfunction} hal::usb::read(control_endpoint &p_endpoint, mem::scatter_span<hal::byte> p_data_in)
```

```{doxygenfunction} hal::usb::read(control_endpoint &p_endpoint, std::span<hal::byte> p_data_in)
```
