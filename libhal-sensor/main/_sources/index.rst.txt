libhal-sensor v2 API documentation
==================================

This reference covers the v2 sensor drivers. Import ``hal.sensor`` to use
them. Readings use the integer units from libhal 5, such as
``hal::nanokelvin`` and ``hal::micro_gravity``.

.. list-table::
   :widths: 30 70
   :header-rows: 0
   :stub-columns: 1

   * - Temperature
     - :doc:`TMP102 <tmp102>`
   * - Rotation
     - :doc:`AS5600 <as5600>`
   * - Motion
     - :doc:`MPU-6050 <mpu6050>`, :doc:`ICM-20948 <icm20948>`

.. toctree::
   :hidden:
   :maxdepth: 1
   :caption: Drivers

   tmp102
   as5600
   mpu6050
   icm20948
